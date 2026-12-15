#!/usr/bin/env python3
"""Add an honest FAQ section + FAQPage JSON-LD to every live GSH article.

Honesty rules enforced here:
- Answers are copied verbatim from the article itself: either its Key Facts
  list (("kf", index)) or the opening sentences of one of its own sections
  (("sec", index, n_sentences)). No new claims are introduced.
- Articles that already carry a visible "Questions readers ask" section keep
  that exact wording; it is only mirrored into FAQPage JSON-LD (the two with
  just two questions get one extra Key-Facts question appended so every
  article ends with 3-4 questions).
- Existing body wording is never changed. New visible FAQs are inserted
  immediately before the "More From Global Social Hub" / Related block.
- Idempotent: articles that already have FAQPage JSON-LD are skipped.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = ROOT / "articles"

# question -> answer source in the same article. ("kf", i) = Key Facts item i;
# ("sec", i, n) = first n sentences of body section i (0-based, Key Facts and
# Sources excluded). Questions were written from each article's own headings
# and Key Facts only.
NEW_FAQ = {
    "africa-splitting-turkana-rift-necking.html": [
        ("How thin has the crust under Kenya's Turkana Rift become?", ("kf", 0)),
        ("What is crustal \"necking\"?", ("kf", 2)),
        ("When did necking begin at Turkana?", ("kf", 3)),
        ("Does \"primed for breakup\" mean a new ocean will form soon?", ("kf", 5)),
    ],
    "ai-data-centers-in-space-starmind.html": [
        ("What did the FCC authorize SpaceX to deploy?", ("kf", 0)),
        ("How would the Starmind satellites work?", ("kf", 1)),
        ("What deadlines does the license set?", ("kf", 2)),
        ("Is the approval unconditional?", ("kf", 4)),
    ],
    "ai-finds-crack-post-quantum-encryption.html": [
        ("What was the headline result of Anthropic's papers?", ("kf", 1)),
        ("Does the new method break ML-KEM or ML-DSA at real key sizes?", ("kf", 2)),
        ("Who discovered the results?", ("kf", 3)),
        ("What do the outside reviewers advise?", ("kf", 4)),
    ],
    "asteroid-bennu-phosphoesters.html": [
        ("What did the team find in samples from asteroid Bennu?", ("kf", 0)),
        ("Why is the detection a first?", ("kf", 1)),
        ("How do researchers propose the molecules formed?", ("kf", 4)),
        ("Does this mean Bennu hosted life?", ("sec", 5, 2)),
    ],
    "battery-waste-32-billion-unitar-report.html": [
        ("What did the first Global Batteries Monitor track?", ("kf", 0)),
        ("How many batteries were discarded in 2024?", ("kf", 1)),
        ("What does the $32 billion figure actually mean?", ("kf", 2)),
        ("How much spent-battery waste is unaccounted for?", ("kf", 5)),
    ],
    "bepicolombo-mercury-orbit.html": [
        ("How many spacecraft have orbited Mercury before BepiColombo?", ("kf", 1)),
        ("What went wrong during the arrival burn?", ("kf", 2)),
        ("What two orbiters does the mission carry?", ("kf", 3)),
        ("How did BepiColombo slow down enough to enter orbit?", ("kf", 4)),
    ],
    "beta-pictoris-d-hidden-planet-webb.html": [
        ("How many planets does Beta Pictoris now have?", ("kf", 0)),
        ("How was Beta Pictoris d found if Webb never saw it?", ("kf", 2)),
        ("How was the hidden planet confirmed?", ("kf", 3)),
        ("How big is Beta Pictoris d, and where does it orbit?", ("kf", 4)),
    ],
    "china-oldest-rocks-plate-tectonics.html": [
        ("How old is the rock from China's Shimen Complex?", ("kf", 0)),
        ("Is it the oldest rock ever confirmed on Earth?", ("kf", 1)),
        ("What suggests the crust was subducted?", ("kf", 3)),
        ("What is the caveat to the plate-tectonics claim?", ("kf", 5)),
    ],
    "deep-ocean-explained.html": [
        ("Where does the deep ocean start?", ("kf", 0)),
        ("What is the deepest point in the ocean?", ("kf", 1)),
        ("How much of the seafloor has been mapped to modern standards?", ("kf", 2)),
        ("When was a living colossal squid first filmed in its habitat?", ("kf", 4)),
    ],
    "enceladus-e-ring-grains-ocean.html": [
        ("What did the team analyze from Saturn's E ring?", ("kf", 0)),
        ("Are the ice grains uniform frozen seawater?", ("kf", 1)),
        ("Why do the salts separate inside the grains?", ("kf", 2)),
        ("Does the study claim to have found life?", ("kf", 5)),
    ],
    "euclid-most-distant-quasar-dun-aonghasa.html": [
        ("What makes the quasar Dún Aonghasa a record-breaker?", ("kf", 0)),
        ("How long ago did its light set out?", ("kf", 1)),
        ("How massive is the black hole powering it?", ("kf", 2)),
        ("How was the quasar confirmed?", ("kf", 3)),
    ],
    "europa-clipper-jupiter-mission.html": [
        ("When did Europa Clipper launch?", ("kf", 0)),
        ("When will it arrive at Jupiter, and how many flybys will it make?", ("kf", 2)),
        ("How thick is Europa's ice shell, and what lies beneath it?", ("kf", 3)),
        ("Is Europa Clipper designed to detect life?", ("sec", 3, 2)),
    ],
    "flip-software-finds-hidden-planet-webb-data.html": [
        ("What did the FLIP software find in Webb's data?", ("kf", 0)),
        ("How does FLIP differ from standard processing?", ("kf", 1)),
        ("How much more sensitive is the method?", ("kf", 2)),
        ("What kind of planet is 51 Eridani b?", ("kf", 4)),
    ],
    "fusion-energy-record-year.html": [
        ("What record did the National Ignition Facility set in April 2025?", ("kf", 0)),
        ("What is ITER designed to produce?", ("kf", 2)),
        ("When is ITER scheduled to operate?", ("kf", 3)),
        ("How much funding have private fusion companies attracted?", ("kf", 4)),
    ],
    "gaia-data-release-4-star-map.html": [
        ("What did ESA release in Gaia Data Release 4?", ("kf", 0)),
        ("How many dormant black holes does DR4 add?", ("kf", 2)),
        ("What records do the new black holes hold?", ("kf", 3)),
        ("What does DR4 say about candidate exoplanets?", ("kf", 4)),
    ],
    "global-chip-factories-race.html": [
        ("What share of advanced chip manufacturing does Taiwan hold?", ("kf", 0)),
        ("How has the U.S. share of chip manufacturing changed?", ("kf", 1)),
        ("What did the U.S. CHIPS and Science Act commit?", ("kf", 2)),
        ("What has TSMC built in Arizona?", ("kf", 3)),
    ],
    "hera-dart-crater-dimorphos.html": [
        ("What did NASA's DART impact achieve in 2022?", ("kf", 0)),
        ("What did the impact leave on Dimorphos?", ("kf", 2)),
        ("How did the impact change Dimorphos's rotation?", ("kf", 3)),
        ("What was the biggest surprise Hera found?", ("kf", 4)),
    ],
    "homo-erectus-teeth-china-discovery.html": [
        ("What teeth did the two Nature studies examine?", ("kf", 0)),
        ("How old are the teeth, and why does that matter?", ("kf", 1)),
        ("What environment did the caves stand in?", ("kf", 2)),
        ("What is the mystery ninth tooth?", ("kf", 3)),
    ],
    "k2-18b-search-for-life.html": [
        ("Where is K2-18b?", ("kf", 0)),
        ("How big is K2-18b compared with Earth?", ("kf", 1)),
        ("What did the April 2025 study report, and how strong was it?", ("kf", 3)),
        ("What did independent reanalyses find?", ("kf", 4)),
    ],
    "lemon-shaped-pulsar-planet-psr-j2322-2650b.html": [
        ("How long is a year on PSR J2322-2650b?", ("kf", 1)),
        ("Why is the planet lemon-shaped?", ("kf", 2)),
        ("What is its atmosphere made of?", ("kf", 4)),
        ("Has diamond rain been observed there?", ("kf", 5)),
    ],
    "moon-south-pole-space-race.html": [
        ("Why can water ice survive at the lunar south pole?", ("kf", 0)),
        ("Why is that water ice valuable?", ("kf", 4)),
        ("What is China's Chang'e-7 mission planned to do?", ("kf", 2)),
        ("What has India already achieved near the south pole?", ("kf", 3)),
    ],
    "neutron-stars-46-minute-meeting-psr-j0653.html": [
        ("What is the system PSR J0653+0443?", ("kf", 0)),
        ("How long does its orbit take, and how stretched is it?", ("kf", 1)),
        ("What happens at closest approach?", ("kf", 2)),
        ("When should the two stars merge?", ("kf", 5)),
    ],
    "oldest-elephant-butchery-ethiopia-2-6-million-years.html": [
        ("What was found at the Ali Toyta 2 site in Ethiopia?", ("kf", 0)),
        ("How much older is it than the previous record?", ("kf", 1)),
        ("How big was the elephant, and what lay around it?", ("kf", 2)),
        ("Does the site prove the elephant was hunted?", ("kf", 5)),
    ],
    "phantom-galaxy-m74-doubled-in-size.html": [
        ("What was revealed around the Phantom Galaxy, M74?", ("kf", 0)),
        ("How wide is M74 now known to be?", ("kf", 1)),
        ("How old are the outer disk's stars?", ("kf", 2)),
        ("What may have triggered the growth?", ("kf", 4)),
    ],
    "renewable-energy-passes-coal.html": [
        ("How did renewables pass coal in 2025?", ("kf", 0)),
        ("How much renewable capacity was there by the end of 2025?", ("kf", 1)),
        ("How much of that capacity is solar?", ("kf", 2)),
        ("What is the hard part now?", ("kf", 4)),
    ],
    "russia-rassvet-starlink-rival-third-launch.html": [
        ("What launched from the Plesetsk Cosmodrome on December 3, 2026?", ("kf", 0)),
        ("How many satellites were in the third Rassvet batch?", ("kf", 1)),
        ("Why does the fleet number 46, not 48?", ("kf", 2)),
        ("How large does Bureau 1440 target the fleet to grow?", ("kf", 4)),
    ],
    "this-week-in-space-science-dec-7-13-2026.html": [
        ("What did Euclid find this week?", ("kf", 0)),
        ("What was found in dust from asteroid Bennu?", ("kf", 1)),
        ("What did an Anthropic model find about post-quantum encryption?", ("kf", 2)),
        ("What did the first Global Batteries Monitor count?", ("kf", 3)),
    ],
    "turning-carbon-dioxide-into-fuel-with-light.html": [
        ("Why is splitting carbon dioxide normally so costly?", ("kf", 0)),
        ("How does the Rice University system work?", ("kf", 1)),
        ("What did it produce under blue light, and for how long?", ("kf", 2)),
        ("Who is licensed to build scalable versions?", ("kf", 3)),
    ],
    "wallabies-first-animal-transport-42000-years.html": [
        ("What does the Science study report humans did 42,000 years ago?", ("kf", 0)),
        ("Which two species were identified?", ("kf", 2)),
        ("Why must the wallabies have arrived by boat?", ("kf", 3)),
        ("How long did the transplanted wallabies survive on the island?", ("kf", 5)),
    ],
    "wooden-satellite-arbosat-iss-test.html": [
        ("What is the ArboSat experiment?", ("kf", 0)),
        ("What will the samples be exposed to outside the space station?", ("kf", 1)),
        ("Who leads the experiment, and how is the material made?", ("kf", 2)),
        ("When do the samples return to Earth?", ("kf", 4)),
    ],
}

# Existing "Questions readers ask" sections with only two questions get one
# extra Key-Facts question appended, in the same format.
SUPPLEMENT = {
    "quantum-computing-explained.html": (
        "How cold are quantum processors kept?", ("kf", 4)),
    "voyager-farthest-human-object.html": (
        "When did Voyager 1 become one full light-day from Earth?", ("kf", 2)),
}


def clean(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def key_facts(text):
    m = re.search(r'class="keyfacts".*?</ul>', text, re.S)
    if not m:  # digest article uses "The Week at a Glance"
        m = re.search(r"The Week at a Glance</h2>\s*<ul>(.*?)</ul>", text, re.S)
    if not m:
        raise ValueError("no Key Facts list found")
    return [clean(li) for li in re.findall(r"<li>(.*?)</li>", m.group(0), re.S)]


def sections(text):
    """Body sections as (heading, [paragraph texts]), Key Facts/Sources out."""
    body = re.search(r'<div class="article-body">(.*?)<div class="sources">',
                     text, re.S)
    if not body:
        raise ValueError("article body not found")
    parts = re.split(r"<h2>(.*?)</h2>", body.group(1))
    out = []
    for i in range(1, len(parts), 2):
        paras = [clean(p) for p in re.findall(r"<p>(.*?)</p>", parts[i + 1], re.S)]
        # drop any email-card text that leaked into the last section
        paras = [p for p in paras if "GLOBAL SOCIAL HUB" not in p
                 and "Signing up is only" not in p]
        out.append((clean(parts[i]), paras))
    return out


def answer_for(text, spec):
    if spec[0] == "kf":
        return key_facts(text)[spec[1]]
    _, idx, n = spec
    para = sections(text)[idx][1][0]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", para)
    return " ".join(sentences[:n])


def faq_jsonld(qas):
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in qas
        ],
    }
    return ('<script type="application/ld+json">\n'
            + json.dumps(data, indent=2, ensure_ascii=False)
            + "\n</script>\n")


def add_jsonld(text, qas):
    """Insert FAQPage JSON-LD right after the existing NewsArticle block."""
    m = re.search(r'<script type="application/ld\+json">.*?</script>\n',
                  text, re.S)
    if not m:
        raise ValueError("existing JSON-LD block not found")
    return text[:m.end()] + faq_jsonld(qas) + text[m.end():]


def visible_faq(qas):
    lines = ['<h2 style="font:bold 22px Georgia,serif;color:var(--navy);'
             'margin:34px 0 4px">Frequently asked questions</h2>']
    for q, a in qas:
        lines.append(
            '<p style="font-size:16.5px;color:#2c3e52;margin:14px 0 0">'
            f"<strong>{html.escape(q)}</strong> {html.escape(a)}</p>")
    return "\n".join(lines) + "\n\n"


def process(path):
    text = path.read_text(encoding="utf-8")
    if "FAQPage" in text:
        return "skip (FAQPage already present)"
    existing = re.search(
        r"<h2>Questions readers ask</h2>(.*?)\n  </div>", text, re.S)
    if existing:
        qas = [(clean(q), clean(a)) for q, a in re.findall(
            r"<p><strong>(.*?)</strong>\s*(.*?)</p>", existing.group(1), re.S)]
        if path.name in SUPPLEMENT:
            q, spec = SUPPLEMENT[path.name]
            a = answer_for(text, spec)
            qas.append((q, a))
            extra = (f"\n<p><strong>{html.escape(q)}</strong> "
                     f"{html.escape(a)}</p>")
            pos = existing.end(1)
            text = text[:pos] + extra + text[pos:]
        text = add_jsonld(text, qas)
        path.write_text(text, encoding="utf-8")
        return f"existing FAQ mirrored to JSON-LD ({len(qas)} Qs)"
    if path.name not in NEW_FAQ:
        raise ValueError(f"no FAQ spec for {path.name}")
    qas = [(q, answer_for(text, spec)) for q, spec in NEW_FAQ[path.name]]
    marker = re.search(
        r'[ ]*<h2 style="[^"]*">More From Global Social Hub</h2>', text)
    if not marker:
        raise ValueError("More/Related marker not found")
    text = text[:marker.start()] + visible_faq(qas) + text[marker.start():]
    text = add_jsonld(text, qas)
    path.write_text(text, encoding="utf-8")
    return f"new FAQ section + JSON-LD ({len(qas)} Qs)"


def main():
    files = sorted(ARTICLES.glob("*.html"))
    print(f"{len(files)} live articles")
    for f in files:
        print(f"{f.name}: {process(f)}")


if __name__ == "__main__":
    sys.exit(main())
