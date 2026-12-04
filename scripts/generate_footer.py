"""Wrap the generated snk SVG and build local Contact Dock artwork (stdlib only)."""
import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from generate_activity import PALETTES, shell, text

ROOT = Path(__file__).resolve().parents[1]
NS = '{http://www.w3.org/2000/svg}'
ET.register_namespace('', NS[1:-1])


def static_panel(width, height, title, body, theme):
    svg = ET.fromstring(shell(width, height, title, '', body, theme, ''))
    svg.find(NS+'desc').text = 'Matrix Glass Terminal panel. Vector artwork with no external dependencies.'
    # The snake alone carries motion; surrounding frame and Contact Dock are static.
    for parent in svg.iter():
        for el in list(parent):
            if el.get('class') in ('scan', 'edge-flow'):
                parent.remove(el)
    for el in svg.iter():
        if el.tag == NS+'style':
            el.text += '\n.matrix,.pulse,.terminal-dot{animation:none}\n'
    return svg


def write_svg(path, svg):
    content = ET.tostring(svg, encoding='unicode')
    path.write_text('\n'.join(line.rstrip() for line in content.splitlines())+'\n', encoding='utf-8')


def wrap_snake(source, theme):
    p = PALETTES[theme]
    snake = ET.parse(source).getroot()
    if snake.tag != NS+'svg':
        raise ValueError('Expected a snake SVG')
    for el in snake.iter():
        if el.tag.split('}')[-1] in ('script', 'foreignObject', 'image'):
            raise ValueError('Unexpected active or external SVG content')
        if any(k.lower().startswith('on') or k.endswith('href') for k in el.attrib):
            raise ValueError('External reference or event attribute is not allowed')
    cells = [el for el in snake if 'c' in el.get('class', '').split()]
    segments = [el for el in snake if 's' in el.get('class', '').split()]
    if not cells or not segments:
        raise ValueError('Expected contribution cells and snake segments')
    for el in list(snake):
        if 'u' in el.get('class', '').split():
            snake.remove(el)  # snk's bottom progress strip, not the grid or snake
    levels = ['#18382c', '#235c43', '#298c61', '#34d399'] if theme == 'dark' else ['#b4dec8', '#78c6a2', '#35a875', '#087f57']
    variables = {'cb': p['edge']+'33', 'cs': p['teal'], 'ce': p['track'], 'c0': p['track'], **{f'c{i+1}': c for i, c in enumerate(levels)}}
    for el in snake.iter(NS+'style'):
        css = re.sub(r':root\{[^}]*\}', '.snake-art{'+''.join(f'--{k}:{v};' for k,v in variables.items())+'}', el.text or '', count=1)
        el.text = css + '\n@media(prefers-reduced-motion:reduce){.snake-art .c,.snake-art .s{animation:none!important}}\n'
    snake.set('class', 'snake-art')
    snake.set('x', '24')
    snake.set('y', '67')
    snake.set('width', '812')
    snake.set('height', '148')
    snake.set('viewBox', '-16 -32 880 160')
    snake.set('role', 'presentation')
    panel = static_panel(860, 250, 'Contribution trail', '', theme)
    panel.find(NS+'title').text = 'Contribution trail — animated emerald–teal snake'
    panel.find(NS+'desc').text = 'Public GitHub contribution calendar with an animated snake. The original bottom progress strip is removed. Reduced motion stops the snake and cell animations.'
    # Insert into the existing clipped canvas, above the static footer trim.
    canvas = next(el for el in panel if el.tag == NS+'g')
    canvas.insert(7, snake)
    return panel


def build_contacts(output):
    for theme, p in PALETTES.items():
        for mobile in (False, True):
            width, height = (422, 228) if mobile else (860, 198)
            body = text(28, 98, 'Have something in mind?', 15, 'muted')
            body += text(28, 139, "Let's build it together.", 26 if mobile else 36, 'heading')
            body += text(28, 175 if mobile else 170, 'Surabaya, Indonesia', 13, 'muted')
            if mobile:
                body += text(28, 194, 'Remote / Hybrid / Onsite', 12, 'muted')
            else:
                body += text(232, 170, 'Remote / Hybrid / Onsite', 13, 'muted')
            svg = static_panel(width, height, 'Open for collaboration', body, theme)
            # Heading has no terminal status dots competing with this longer title.
            for el in list(svg.iter(NS+'g')):
                if len(el) == 3 and all(child.tag == NS+'circle' for child in el):
                    for parent in svg.iter():
                        if el in list(parent):
                            parent.remove(el)
                            break
            write_svg(output/f'contact{"-mobile" if mobile else ""}-{theme}.svg', svg)
        for name, label, primary in [('email', 'Email me', True), ('github', 'Explore GitHub', False)]:
            fill = p['accent'] if primary else p['glass']
            ink = '#08271d' if theme == 'dark' and primary else '#ffffff' if primary else p['fg']
            svg = ET.Element(NS+'svg', {'width':'210','height':'60','viewBox':'0 0 210 60','role':'img','aria-labelledby':'title'})
            ET.SubElement(svg, NS+'title', {'id':'title'}).text = label
            ET.SubElement(svg, NS+'rect', {'x':'6','y':'8','width':'202','height':'48','rx':'8','fill':p['fg'],'opacity':'.25'})
            ET.SubElement(svg, NS+'rect', {'x':'1','y':'1','width':'202','height':'48','rx':'8','fill':fill,'stroke':p['accent']})
            ET.SubElement(svg, NS+'text', {'x':'21','y':'31','font-family':"'Segoe UI',Arial,sans-serif",'font-size':'16','font-weight':'600','fill':ink}).text = label
            ET.SubElement(svg, NS+'path', {'d':'M171 32l12-12m-12 0h12v12','fill':'none','stroke':ink,'stroke-width':'1.8','stroke-linecap':'round','stroke-linejoin':'round'})
            write_svg(output/f'{name}-{theme}.svg', svg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snake', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--contacts', action='store_true', help='Also rebuild static Contact Dock files')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for theme in PALETTES:
        write_svg(args.output/f'contribution-terminal-{theme}.svg', wrap_snake(args.snake, theme))
    if args.contacts:
        build_contacts(args.output)
    print('Contribution Terminal generated with original snake motion and themed palette.')


if __name__ == '__main__':
    main()
