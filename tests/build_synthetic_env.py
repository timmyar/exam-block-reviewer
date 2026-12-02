"""Build a disposable Anki base folder containing ONLY original synthetic content.

    python -I tests/build_synthetic_env.py BASE_DIR

No personal collection, no third-party cards/media/templates. Note type, card text and images are
created here from scratch (text written for this project; images drawn programmatically).
The profile cannot sync (no login, auto-sync off, update checks off).
"""

from __future__ import annotations

import os
import shutil
import sys

sys.path.insert(0, "/Applications/Anki.app/Contents/Resources/app_packages")
from anki.collection import Collection  # noqa: E402
from aqt.profiles import ProfileManager  # noqa: E402

base = os.path.abspath(sys.argv[1])
if os.path.exists(base):
    sys.exit(f"refusing to overwrite existing folder: {base}")
os.makedirs(os.path.join(base, "addons21"))
pm = ProfileManager(ProfileManager.get_created_base_folder(base))
pm.setupMeta()
pm.create("Test")
pm.load("Test")
pm.profile["autoSync"] = False
pm.profile["syncKey"] = None
pm.meta["firstRun"] = False
pm.meta["defaultLang"] = "en_US"
pm.set_check_for_addon_updates(False)
pm.set_update_check(False)
pm.save()
os.makedirs(os.path.join(base, "Test"), exist_ok=True)
col = Collection(os.path.join(base, "Test", "collection.anki2"))

# ---------- original synthetic cloze note type (mimics common shared-deck conventions:
# large centered text, a collapsible resource button, an Extra field, a countdown .timer element)
mm = col.models
nt = mm.new("EBR Synthetic Cloze")
nt["type"] = 1  # cloze
for name in ("Text", "Extra", "Resource"):
    mm.add_field(nt, mm.new_field(name))
t = mm.new_template("Cloze")
t["qfmt"] = '<div id="text">{{cloze:Text}}</div><div class="timer"></div>'
t["afmt"] = ('<div id="text">{{cloze:Text}}</div><hr id="answer">'
             '{{#Extra}}<div id="extra">{{Extra}}</div>{{/Extra}}'
             '{{#Resource}}<button class="button-general" onclick="var d=document.getElementById(\'res\');'
             'd.style.display=d.style.display===\'none\'?\'block\':\'none\'">Resource</button>'
             '<div id="res" class="hints" style="display:none">{{Resource}}</div>{{/Resource}}')
mm.add_template(nt, t)
nt["css"] = (".card{font-family:Arial;font-size:28px;text-align:center;color:#000;background:#d1cfce}"
             ".cloze{font-weight:bold;color:blue}#extra{font-style:italic;color:navy}"
             "ul,ol{max-width:50%;margin:auto;text-align:left}table{margin:auto;border-collapse:collapse}"
             "td,th{border:1px solid #999;padding:4px 8px}.nightMode.card{background:#272828;color:#fff}")
mm.add(nt)
nt = mm.by_name("EBR Synthetic Cloze")

did = col.decks.id("Synthetic Demo")
facts = [
    ("The {{c1::sinoatrial node}} is the normal pacemaker of the heart.", "Its rate is modulated by autonomic input."),
    ("Insulin is released by pancreatic {{c1::beta}} cells.", "Glucagon comes from alpha cells."),
    ("The {{c1::phrenic}} nerve supplies the diaphragm.", "Roots C3–C5."),
    ("Red blood cells lack a {{c1::nucleus}} when mature.", ""),
    ("{{c1::Surfactant}} lowers alveolar surface tension.", "Produced by type II pneumocytes."),
    ("The loop of Henle concentrates urine via {{c1::countercurrent multiplication}}.", ""),
    ("Vitamin {{c1::K}} is required to activate several clotting factors.", ""),
    ("The {{c1::hippocampus}} is central to forming new declarative memories.", ""),
    ("Bile is stored in the {{c1::gallbladder}}.", "It is produced by the liver."),
    ("Platelets arise from {{c1::megakaryocytes}}.", ""),
    ("{{c1::Aldosterone}} increases sodium reabsorption in the distal nephron.", ""),
    ("The {{c1::vagus}} nerve carries most parasympathetic output to thoracic organs.", ""),
    ("Hemoglobin binds oxygen via {{c1::iron}} in its heme groups.", ""),
    ("The {{c1::thyroid}} gland produces T4 and T3.", ""),
    ("Neutrophils are the most common white cell in {{c1::adult}} blood.", ""),
    ("The {{c1::cerebellum}} coordinates fine motor movement.", "Lesions cause ataxia."),
    ("Pepsin is secreted as the inactive precursor {{c1::pepsinogen}}.", ""),
    ("The {{c1::left ventricle}} pumps blood into the aorta.", ""),
    ("Antibodies are produced by {{c1::plasma cells}}.", ""),
    ("The {{c1::ureters}} carry urine from kidneys to bladder.", ""),
    ("Osteoclasts {{c1::resorb}} bone; osteoblasts {{c2::build}} it.", ""),
    ("The {{c1::pituitary}} gland sits in the sella turcica.", ""),
]
tables = [
    ('Compare the two synthetic categories:<br><table><tr><th>Feature</th><th>Group A</th><th>Group B</th></tr>'
     '<tr><td>Onset</td><td>{{c1::fast}}</td><td>slow</td></tr><tr><td>Marker</td><td>X</td><td>{{c2::Y}}</td></tr></table>'),
    ('<table><tr><th>Step</th><th>Location</th></tr><tr><td>1</td><td>{{c1::Proximal}}</td></tr><tr><td>2</td><td>Distal</td></tr></table>'),
]

# images drawn programmatically (original)
from PyQt6.QtCore import QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

app = QGuiApplication.instance() or QGuiApplication(["x", "-platform", "offscreen"])
img_names = []
for i, (title, color) in enumerate((("Synthetic diagram A", "#3a7ca5"), ("Synthetic diagram B", "#81a684"), ("Synthetic diagram C", "#c97b63"))):
    im = QImage(640, 360, QImage.Format.Format_RGB32)
    im.fill(QColor("#ffffff"))
    p = QPainter(im)
    p.setPen(QPen(QColor("#333333"), 3))
    p.setBrush(QColor(color))
    p.drawEllipse(QRectF(60 + i * 30, 70, 220, 220))
    p.drawRect(QRectF(340, 110, 220, 140))
    p.setFont(QFont("Arial", 20))
    p.drawText(QRectF(0, 10, 640, 40), Qt.AlignmentFlag.AlignCenter, title)
    p.end()
    fn = f"ebr_synthetic_{i}.png"
    im.save(os.path.join(col.media.dir(), fn))
    img_names.append(fn)

# generated audio (original 0.6 s sine tone) -> first card, to exercise autoplay/replay
import math, struct, wave  # noqa: E402
tone = os.path.join(col.media.dir(), "ebr_tone.wav")
with wave.open(tone, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 22050))) for i in range(int(22050 * 0.6))))
n = col.new_note(nt)
n["Text"] = "Listen: [sound:ebr_tone.wav] The tone's pitch name is {{c1::A4}}."
col.add_note(n, did)

n_added = 1
for text, extra in facts:
    n = col.new_note(nt)
    n["Text"] = text
    n["Extra"] = extra
    n["Resource"] = "Original synthetic resource text for testing collapsible sections." if n_added % 3 == 0 else ""
    col.add_note(n, did)
    n_added += 1
for text in tables:
    n = col.new_note(nt)
    n["Text"] = text
    col.add_note(n, did)
    n_added += 1
for i, fn in enumerate(img_names):
    n = col.new_note(nt)
    n["Text"] = f'Identify the shape on the {{{{c1::{"left" if i % 2 == 0 else "right"}}}}}.<br><img src="{fn}">'
    col.add_note(n, did)
    n_added += 1

# extra plain synthetic cards so a single session can exceed 100 cards
for k in range(110):
    n = col.new_note(nt)
    n["Text"] = f"Synthetic practice item {k + 1}: the answer is {{{{c1::token {k + 1}}}}}."
    col.add_note(n, did)
    n_added += 1

# native image occlusion (if this Anki build exposes the API)
io_status = "skipped"
try:
    io_nt = col.models.by_name("Image Occlusion")
    if io_nt is None:
        col.add_image_occlusion_notetype()
        io_nt = col.models.by_name("Image Occlusion")
    res = col.add_image_occlusion_note(
        notetype_id=io_nt["id"],
        image_path=os.path.join(col.media.dir(), img_names[0]),
        occlusions="{{c1::image-occlusion:rect:left=.53:top=.3:width=.35:height=.4:oi=1}}",
        header="Synthetic occlusion",
        back_extra="",
        tags=[],
    )
    # move the new IO card(s) into the demo deck
    cids = col.find_cards('"note:Image Occlusion"')
    col.set_deck(cids, did)
    io_status = f"added ({len(cids)} card)"
except Exception as e:  # pragma: no cover
    io_status = f"unavailable: {e}"

# test deck options: allow long sessions (default limit is 20 new cards/day)
conf = col.decks.config_dict_for_deck_id(did)
conf["new"]["perDay"] = 9999
conf["rev"]["perDay"] = 9999
col.decks.update_config(conf)
col.decks.select(did)
col.close(downgrade=False)
print(f"OK {base}: {n_added} synthetic cloze notes, images={len(img_names)}, image occlusion: {io_status}")
