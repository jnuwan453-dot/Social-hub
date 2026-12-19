#!/usr/bin/env python3
"""GSH visual-first retrofit 2026-12-19 (rule 93): photo first, minimal top
words, title/meta/H1 matched to search words. Mechanical + editorial dict.
No facts invented: intro line = first sentence of existing meta; Key
Takeaways = first 3 existing bullets verbatim (numbers bolded); caption =
first sentence + existing credit; H2 question forms keep anchor ids."""
import re, sys, html, json
from pathlib import Path
ROOT = Path('/home/hatch/workspace/gsh-site')
SUFFIX = ' | Global Social Hub'

# slug -> new title head (H1 = same). Only where current title/H1 mismatch
# or search term missing/overlong. Honest, from existing page content.
TITLES = {
 'africa-splitting-turkana-rift-necking': 'Is Africa Splitting in Two? The Rift, Measured',
 'ai-data-centers-in-space-starmind': 'AI Data Centers in Space: A Million Plan',
 'ai-finds-crack-post-quantum-encryption': 'AI Found a Crack in Quantum-Proof Encryption',
 'artemis-back-to-the-moon': 'Artemis: NASA’s Return to the Moon',
 'asteroid-bennu-phosphoesters': 'Asteroid Bennu: Life’s Key Bond in Dust',
 'battery-waste-32-billion-unitar-report': 'Battery Waste: $32 Billion Thrown Away',
 'bepicolombo-mercury-orbit': 'BepiColombo: Finally in Orbit Around Mercury',
 'beta-pictoris-d-hidden-planet-webb': 'Beta Pictoris d: The Hidden Planet Webb Found',
 'cartagena-390-skulls-roman-amphitheater': '390 Skulls Under Cartagena’s Roman Arena',
 'china-oldest-rocks-plate-tectonics': 'Earth’s Second-Oldest Rock and Plate Tectonics',
 'cooling-overtakes-heating-iea-2026': 'Cooling Passed Heating for the First Time Ever',
 'crispr-gene-editing-explained': 'What Is CRISPR? Gene Editing, Explained Simply',
 'deep-ocean-explained': 'The Deep Ocean: Earth’s Last Great Frontier',
 'dinosaur-blood-heme-fossil': 'Dinosaur Blood in a 115M-Year-Old Bone',
 'enceladus-e-ring-grains-ocean': 'Enceladus: Saturn’s Ring of Ocean Spray',
 'euclid-most-distant-quasar-dun-aonghasa': 'Most Distant Quasar Ever Seen, Found by Euclid',
 'europa-clipper-jupiter-mission': 'Europa Clipper: NASA’s Voyage to an Ocean Moon',
 'flip-software-finds-hidden-planet-webb-data': 'A Hidden Planet Was Found in Webb’s Old Photos',
 'fusion-energy-record-year': 'Fusion Energy’s Record Year, Explained',
 'gaia-data-release-4-star-map': 'Gaia Map: 2.8 Billion Stars Mapped',
 'global-chip-factories-race': 'Chip Race: Why Nations Build Factories',
 'hera-dart-crater-dimorphos': 'Hera Revisits the Asteroid NASA Punched',
 'homo-erectus-teeth-china-discovery': 'Homo Erectus Teeth Rewrite the Story in China',
 'how-ai-chatbots-work': 'How Do AI Chatbots Work? Inside the Machine',
 'how-starlink-works': 'How Does Starlink Work? Internet From Orbit',
 'human-brain-86-billion-neurons': 'How Many Neurons in the Brain? 86 Billion',
 'ice-age-france-woman-siberian-dna': '23,000-Year-Old Woman With Siberian DNA',
 'k2-18b-search-for-life': 'K2-18b: Is There Life on This Distant World?',
 'kessler-syndrome-space-junk': 'What Is Kessler Syndrome? Space Junk',
 'lemon-shaped-pulsar-planet-psr-j2322-2650b': 'Lemon-Shaped Planet With Diamond Rain Found',
 'moon-south-pole-space-race': 'Why Everyone Wants the Moon’s South Pole',
 'neutron-stars-46-minute-meeting-psr-j0653': 'Dead Stars Meet 46 Minutes, Part 79 Days',
 'new-species-discovered-2025': 'New Species Discovered in 2025: 72 in One Year',
 'nuclear-spaceship-mars-sr1-freedom': 'Nuclear Spaceship to Mars: NASA’s SR-1 Freedom',
 'oldest-elephant-butchery-ethiopia-2-6-million-years': 'Elephant Butchered 2.6 Million Years Ago',
 'phantom-galaxy-m74-doubled-in-size': 'Phantom Galaxy M74 Just Doubled in Size',
 'quantum-computing-explained': 'What Is Quantum Computing? Explained Simply',
 'renewable-energy-passes-coal': 'Renewable Energy Passed Coal at Last',
 'robots-report-for-work': 'Robots at Work: 4 Million in Factories',
 'roman-telescope-first-images-l2': 'Roman Telescope: 300 Million Stars',
 'russia-rassvet-starlink-rival-third-launch': 'Russia’s Starlink Rival Grows Again',
 'sagittarius-a-black-hole': 'Sagittarius A*: The Black Hole at Our Center',
 'supervolcanoes-yellowstone-explained': 'Yellowstone Supervolcano: What Would Happen?',
 'this-week-in-space-science-dec-7-13-2026': 'This Week in Space: 5 Big Stories (Dec 7–13)',
 'turning-carbon-dioxide-into-fuel-with-light': 'Turning CO2 Into Fuel Using Only Light',
 'voyager-farthest-human-object': 'Voyager 1: How Far Is It From Earth Now?',
 'wallabies-first-animal-transport-42000-years': 'Wallabies by Boat, 42,000 Years Ago',
 'west-tokamak-39-minute-plasma-record': '39 Minutes of Artificial Sun: Record',
 'what-is-a-black-hole': 'What Is a Black Hole? Explained Simply',
 'whirligig-beetle-vanishes-underwater-tenth-second': 'Beetle Vanishes Underwater in 0.1 Seconds',
 'wooden-satellite-arbosat-iss-test': 'Wooden Satellite: Wood Being Tested in Orbit',
 # queued: titles already search-matched Dec 19; trim overlong only
 'what-is-dark-matter': 'What Is Dark Matter? The Invisible 27%',
 'ai-predicted-new-superconductor-ptpb3bi': 'AI Predicted a New Superconductor — Right',
 'plateosaurus-romeo-juliet-mud-trap-switzerland': 'Two Dinosaurs, Fingers Touching, 200M Years',
 'jerusalem-2800-year-rainwater-channel-city-of-david': '2,800-Year-Old Jerusalem Channel Mystery',
 'webb-hebe-first-stars-population-iii': 'First Stars Found? Webb Sees Hebe’s Stars',
}
# slug -> {old H2 text: question form} (anchor ids unchanged)
H2Q = {
 'africa-splitting-turkana-rift-necking': {'How a continent breaks: stretch, neck, rupture':'How does a continent break apart?','Thirteen kilometers of crust':'How thick is the crust there now?','The rift that preserved our own ancestors':'Why did this rift preserve our ancestors?','Primed — but patient':'When will Africa finally split?'},
 'ai-finds-crack-post-quantum-encryption': {'What was actually found':'What did the AI actually find?','An AI did the mathematics':'How did an AI do the mathematics?'},
 'ai-names-unknown-molecules-iceberg': {'What happened':'What happened?','Why it matters':'Why does it matter?','What it cannot do — yet':'What can it not do yet?'},
 'asteroid-bennu-phosphoesters': {'A pinch of dust from a rubble pile':'What is asteroid Bennu?','What the team found':'What did the team find in the dust?','Why this bond is such a big deal':'Why is this bond such a big deal?','Made in drying puddles on a dead world':'How was it made without life?','How they know it is not contamination':'How do they know it is not contamination?','What it does not mean':'Does this mean Bennu hosted life?'},
 'battery-waste-32-billion-unitar-report': {'An “urban mine” worth $32 billion':'How much is this “urban mine” worth?','The 43 percent that left no trace':'Where did 43 percent of it go?'},
 'bepicolombo-mercury-orbit': {'Why Mercury fights back':'Why is Mercury so hard to orbit?','Eight years of falling, carefully':'Why did the trip take eight years?','Two orbiters, two very different jobs':'What will the two orbiters do?','What happens next':'What happens next?'},
 'beta-pictoris-d-hidden-planet-webb': {'Checking the ghost was real':'How did they check the ghost was real?','Why the trick matters':'Why does this trick matter?'},
 'cartagena-390-skulls-roman-amphitheater': {'What was found under the seating':'What was found under the seating?','Why this discovery matters':'Why does this discovery matter?','What happens next':'What happens next?'},
 'china-oldest-rocks-plate-tectonics': {'What the rock remembers':'What does the rock remember?','Why that would rewrite the textbooks':'Why would that rewrite the textbooks?'},
 'cooling-overtakes-heating-iea-2026': {'What happened':'What happened?','Why cooling flipped past heating':'Why did cooling pass heating?','Why it matters':'Why does it matter?'},
 'crispr-gene-editing-explained': {'Scissors borrowed from bacteria':'How does CRISPR cut DNA?','A treatment built for one baby':'Can CRISPR treat a single baby?','What comes next':'What comes next for CRISPR?'},
 'deep-ocean-explained': {'A world in layers':'What are the layers of the deep ocean?','Life that makes its own light':'What lives in total darkness?','The map is mostly blank':'How much of the seafloor is mapped?'},
 'dinosaur-blood-heme-fossil': {'Meet the dinosaur':'Which dinosaur was it?','What the microscope saw':'What did the microscope see?'},
 'enceladus-e-ring-grains-ocean': {'The moon that sprays its ocean into space':'How does Enceladus spray its ocean into space?','How an ocean sorts itself':'How does an ocean sort itself?','What it means for the search for life':'What does it mean for the search for life?'},
 'euclid-most-distant-quasar-dun-aonghasa': {'Too big, too early':'How can it be so big, so early?','How they know':'How do they know?','An oddly quiet appetite':'Why is it so quiet?'},
 'europa-clipper-jupiter-mission': {'An ocean under the ice':'Is there an ocean under Europa’s ice?','Seeing through ice':'How will it see through the ice?'},
 'flip-software-finds-hidden-planet-webb-data': {'The glare problem':'What is the glare problem?','Why archives are the new frontier':'Why are archives the new frontier?'},
 'fusion-energy-record-year': {'The giant in France':'What is the giant machine in France?','Why this decade is different':'Why is this decade different?','What still stands in the way':'What still stands in the way?'},
 'gaia-data-release-4-star-map': {'Black holes that do not shine':'How do you find black holes that do not shine?','The work is just starting':'What work is just starting?'},
 'global-chip-factories-race': {'How the world became dependent':'How did the world become dependent?','Why factories became geopolitics':'Why did chip factories become geopolitics?'},
 'hera-dart-crater-dimorphos': {'A crater the size of a stadium':'How big is the crater?','The mystery boulders':'What are the mystery boulders?','What happens next':'What happens next?'},
 'homo-erectus-teeth-china-discovery': {'Nine teeth in two caves':'What was found in the two caves?','The tooth that doesn’t fit':'Why doesn’t one tooth fit?','How a tooth testifies':'How can a tooth testify?'},
 'how-ai-chatbots-work': {'The transformer: paying attention':'What is a transformer?','Why it sometimes sounds sure but is wrong':'Why does it sound sure but get things wrong?'},
 'how-starlink-works': {'Why low orbit changes everything':'Why does low orbit change everything?','How your request travels':'How does your request travel?','The costs of a crowded sky':'What are the costs of a crowded sky?'},
 'human-brain-86-billion-neurons': {'Counting the uncountable':'How do you count 86 billion neurons?','Why the numbers matter':'Why do the numbers matter?'},
 'ice-age-france-woman-siberian-dna': {'What was found':'What was found?','Why it matters':'Why does it matter?'},
 'k2-18b-search-for-life': {'The pushback':'Why are other scientists pushing back?','What would settle it':'What would settle the question?','What is actually settled':'What is actually settled?'},
 'kessler-syndrome-space-junk': {'A prediction from 1978':'Who predicted this in 1978?','Why small pieces are a big threat':'Why are small pieces a big threat?','Why it matters to you':'Why does it matter to you?'},
 'lemon-shaped-pulsar-planet-psr-j2322-2650b': {'A year that lasts 7.8 hours':'How can a year last 7.8 hours?','Why Webb could see it at all':'How could Webb see it at all?','Why it matters':'Why does it matter?','What happens next':'What happens next?'},
 'moon-south-pole-space-race': {'Water where the sun never shines':'Is there water at the Moon’s south pole?','Why it matters now':'Why does it matter now?'},
 'new-species-discovered-2025': {'Hiding in plain sight':'How were they hiding in plain sight?','Why a name is a lifeline':'Why is a name a lifeline?'},
 'nuclear-spaceship-mars-sr1-freedom': {'Three kinds of nuclear power in space':'What are the three kinds of nuclear power in space?','What changed in November 2026':'What changed in November 2026?','Three helicopters for Mars':'Why three helicopters for Mars?'},
 'oldest-elephant-butchery-ethiopia-2-6-million-years': {'A tusk in a hillside':'What was found in the hillside?','What this does — and does not — prove':'What does this prove — and not prove?'},
 'phantom-galaxy-m74-doubled-in-size': {'A galaxy that doubled in a blink':'How did a galaxy double in a blink?','A neighbor’s passing nudge':'Did a neighbor cause it?'},
 'quantum-computing-explained': {'Bits versus qubits':'What is a qubit?','The real enemy: errors':'Why are errors the real enemy?','What quantum computers will — and won’t — do':'What will quantum computers do — and not do?','Why a qubit is not just a faster bit':'Why is a qubit not just a faster bit?'},
 'renewable-energy-passes-coal': {'Solar did the heavy lifting':'How did solar do the heavy lifting?','China’s outsized role':'What was China’s role?'},
 'robots-report-for-work': {'Enter the humanoids':'Are humanoid robots joining the workforce?','What it means for human jobs':'What does it mean for human jobs?'},
 'roman-telescope-first-images-l2': {'Why it matters: the big picture, at last':'Why does it matter?'},
 'russia-rassvet-starlink-rival-third-launch': {'Why the fleet numbers 46, not 48':'Why does the fleet number 46, not 48?','The road from 46 to 250':'Can it grow from 46 to 250?'},
 'sagittarius-a-black-hole': {'Weighing the invisible':'How do you weigh the invisible?','Photographing a shadow':'How do you photograph a shadow?','Why the image was so hard to get':'Why was the image so hard to get?'},
 'supervolcanoes-yellowstone-explained': {'What makes a volcano “super”':'What makes a volcano “super”?','“Overdue” is a myth':'Is Yellowstone overdue to erupt?','Watched around the clock':'How is Yellowstone watched?'},
 'turning-carbon-dioxide-into-fuel-with-light': {'Why carbon dioxide is so hard to crack':'Why is carbon dioxide so hard to crack?','What the numbers show':'What do the numbers show?','Why the oxygen sponge matters so much':'Why does the oxygen sponge matter?','What would have to happen next':'What would have to happen next?'},
 'voyager-farthest-human-object': {'A grand tour of the giants':'What did Voyager tour?','Running on empty, gracefully':'How is it still running?'},
 'wallabies-first-animal-transport-42000-years': {'Bones that should not be there':'Why should these bones not be there?','Why they must have come by boat — alive':'Why must they have come by boat, alive?'},
 'west-tokamak-39-minute-plasma-record': {'Why keeping plasma alive is so hard':'Why is keeping plasma alive so hard?','What the record does — and does not — prove':'What does the record prove — and not prove?','Why ITER cares about a smaller machine’s marathon':'Why does ITER care?'},
 'what-is-a-black-hole': {'How a black hole forms':'How does a black hole form?','The event horizon: the point of no return':'What is the event horizon?','Three sizes of monster':'What are the three sizes of black hole?','Myths versus facts':'What are the myths — and the facts?'},
 'whirligig-beetle-vanishes-underwater-tenth-second': {'What happened':'What happened?','Why breaking the surface is so hard':'Why is breaking the surface so hard?','Why it matters':'Why does it matter?'},
 'wooden-satellite-arbosat-iss-test': {'Not lumber: what densified wood is':'What is densified wood?','Why anyone wants wood up there':'Why would anyone want wood in space?','The verdict comes in 2027':'When will we know if it worked?'},
}

def esc_attr(s): return html.escape(s, quote=True)

def retrofit(path: Path):
    s = path.read_text(); orig = s; slug = path.stem
    notes = []
    # --- title / H1 sync
    t = re.search(r'<title>([^<]*)</title>', s).group(1)
    head_old = html.unescape(t).replace(SUFFIX, '')
    head_new = TITLES.get(slug, head_old)
    if len(head_new + SUFFIX) > 66: notes.append(f'TITLE LONG {len(head_new+SUFFIX)}')
    s = s.replace(f'<title>{t}</title>', f'<title>{esc_attr(head_new + SUFFIX)}</title>')
    for pat in [r'(<meta property="og:title" content=")[^"]*(")',
                r'(<meta name="twitter:title" content=")[^"]*(")']:
        s = re.sub(pat, lambda m: m.group(1) + esc_attr(head_new + SUFFIX) + m.group(2), s)
    s = re.sub(r'(<h1[^>]*>).*?(</h1>)', lambda m: m.group(1) + html.escape(head_new) + m.group(2), s, count=1, flags=re.S)
    # schema headline + breadcrumb last name
    s = re.sub(r'"headline": "[^"]*"', '"headline": ' + json.dumps(head_new, ensure_ascii=False), s)
    s = re.sub(r'("position": 3, "name": )"[^"]*"', r'\g<1>' + json.dumps(head_new, ensure_ascii=False), s)
    # --- meta trim if >160
    m = re.search(r'(<meta name="description" content=")([^"]*)(")', s)
    if m and len(html.unescape(m.group(2))) > 160:
        meta = html.unescape(m.group(2))
        cut = meta[:157].rsplit(' ', 1)[0].rstrip(' ,;:—-') + '.'
        if '..' in cut: cut = cut.replace('..', '.')
        s = s[:m.start(2)] + esc_attr(cut) + s[m.end(2):]
        notes.append(f'meta {len(meta)}->{len(cut)}')
        # sync og/twitter description if identical to old meta
        s = s.replace(esc_attr(meta), esc_attr(cut))
    meta_now = html.unescape(re.search(r'name="description" content="([^"]*)"', s).group(1))
    # --- breadcrumb trim (drop current-page span)
    s = re.sub(r' &rsaquo; <span aria-current="page">.*?</span>', '', s)
    # --- hero figure: caption trim + move above category
    fig = re.search(r' *<figure class="hero-figure".*?</figure>\n', s, re.S)
    if not fig: return None, ['NO HERO FIGURE']
    f = fig.group(0)
    cap = re.search(r'(<figcaption[^>]*>)(.*?)(</figcaption>)', f, re.S)
    if cap:
        ctext = html.unescape(re.sub(r'<[^>]+>', '', cap.group(2))).strip()
        if len(ctext) > 110:
            credit = re.search(r'\(Image:[^)]*\)', ctext)
            first = re.split(r'(?<=[.!?])\s', ctext)[0].strip()
            newcap = first
            if credit and credit.group(0) not in first:
                newcap = (first.rstrip('.') + '. ' + credit.group(0)) if len(first) < 80 else credit.group(0)
            if len(newcap) > 110 and credit:
                alt = re.search(r'alt="([^"]*)"', f)
                subj = html.unescape(alt.group(1)).split(',')[0].strip() if alt else ''
                newcap = (subj + '. ' + credit.group(0)) if 3 < len(subj) < 60 else credit.group(0)
            if credit and newcap == credit.group(0):
                alt = re.search(r'alt="([^"]*)"', f)
                subj = html.unescape(alt.group(1)).split(',')[0].strip() if alt else ''
                if 3 < len(subj) < 60: newcap = subj + '. ' + credit.group(0)
            if len(newcap) > 110:
                subj = re.split(r'[,—–]', ctext)[0].strip()
                newcap = subj + ('. ' + credit.group(0) if credit and credit.group(0) not in subj else '.')
            f = f[:cap.start(2)] + html.escape(newcap) + f[cap.end(2):]
            notes.append(f'caption {len(ctext)}->{len(newcap)}')
    f = f.replace('style="margin:0"', 'style="margin:0 0 6px"')
    if 'max-height:none' not in f:
        f = f.replace('fetchpriority="high">', 'fetchpriority="high" style="max-height:none">')
    s = s.replace(fig.group(0), '', 1)
    cat = re.search(r' *<span class="category[^>]*>.*?</span>\n', s)
    if not cat: return None, ['NO CATEGORY']
    s = s[:cat.start()] + f + s[cat.start():]
    # --- intro line after meta div (first sentence of meta, if not already present)
    if 'font-size:1.18rem' not in s:
        intro = re.split(r'(?<=[.!?])\s', meta_now)[0].strip()
        if 30 <= len(intro) <= 140:
            intro_html = ('  <p style="font-size:1.18rem;line-height:1.55;margin:14px 0 22px;'
                          'color:var(--ink,#1a2332)">' + html.escape(intro) + '</p>\n')
            mm = re.search(r'( *<div class="meta">.*?</div>\n)', s, re.S)
            s = s[:mm.end()] + intro_html + s[mm.end():]
            notes.append('intro added')
    # --- Key Takeaways -> first 3 bullets, bold numbers
    kt = re.search(r'(<div class="keyfacts key-takeaways">\s*<h2>Key Takeaways</h2>\s*<ul>)(.*?)(</ul>)', s, re.S)
    if kt:
        lis = re.findall(r'<li>.*?</li>', kt.group(2), re.S)
        if len(lis) > 3:
            keep = []
            for li in lis[:3]:
                if '<strong>' not in li:
                    li = re.sub(r'(\$[\d][\d,]*\.?\d*\s?(?:billion|million|trillion)?|[\d][\d,]*\.?\d*\s?(?:%|billion|million|trillion|years ago|light-years|miles|feet))',
                                r'<strong>\1</strong>', li, count=2)
                keep.append('      ' + li)
            s = s[:kt.start(2)] + '\n' + '\n'.join(keep) + '\n    ' + s[kt.end(2):]
            notes.append(f'KT {len(lis)}->3')
    # --- H2 question forms (keep ids; update TOC labels too)
    for old, new in H2Q.get(slug, {}).items():
        if f'>{html.escape(old)}</h2>' in s or f'>{old}</h2>' in s:
            s = s.replace(f'>{old}</h2>', f'>{new}</h2>')
            s = s.replace(f'>{html.escape(old)}</h2>', f'>{html.escape(new)}</h2>')
            # TOC label
            s = re.sub(r'(<a href="#[^"]+">)' + re.escape(old) + r'(</a>)', r'\g<1>' + new + r'\g<2>', s)
            s = re.sub(r'(<a href="#[^"]+">)' + re.escape(html.escape(old)) + r'(</a>)', r'\g<1>' + html.escape(new) + r'\g<2>', s)
        else:
            notes.append(f'H2 NOT FOUND: {old[:40]}')
    # --- TOC -> compact pills
    toc = re.search(r' *<nav class="toc".*?</nav>\n', s, re.S)
    if toc and 'border-radius:999px' not in toc.group(0):
        links = re.findall(r'<a href="(#[^"]+)"[^>]*>(.*?)</a>', toc.group(0))
        pills = '\n'.join(
            f'    <a href="{h}" style="padding:6px 12px;border:1px solid var(--line,#d8dee7);'
            f'border-radius:999px;font-size:.88rem;text-decoration:none;color:inherit">{label}</a>'
            for h, label in links)
        newtoc = ('  <nav class="toc" aria-label="Table of contents" style="margin:0 0 26px;display:flex;'
                  'flex-wrap:wrap;gap:8px;align-items:center">\n'
                  '    <strong style="font-size:.85rem;letter-spacing:.04em;text-transform:uppercase;'
                  'color:var(--muted,#5b6b7f)">In this article</strong>\n' + pills + '\n  </nav>\n')
        s = s[:toc.start()] + newtoc + s[toc.end():]
        notes.append(f'TOC pills {len(links)}')
    return (s if s != orig else None), notes

if __name__ == '__main__':
    files = [Path(p) for p in sys.argv[1:]]
    for p in files:
        new, notes = retrofit(p)
        if new: p.write_text(new)
        print(p.name, 'CHANGED' if new else 'unchanged', '; '.join(notes))
