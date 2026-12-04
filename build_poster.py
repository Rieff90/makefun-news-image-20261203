"""Original editorial poster reconstructed solely from the written handoff.

Build-time only: Pillow plus locally supplied Inter and Caladea fonts.
The committed asset is served by main.py without these dependencies.
"""
import argparse
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

S = 2
ROOT = Path(__file__).resolve().parent
BG, WHITE, BORDER = "#F6F2E9", "#FFFFFF", "#D5CCB8"
NAVY, INK, BODY, MUTED = "#0B192C", "#1E293B", "#334155", "#64748B"
RED, GOLD, COBALT = "#B91C1C", "#F2B705", "#0284C7"
BADGES = {"CONFIRMED": "#15803D", "OFFICIAL": "#1D4ED8", "REPORTED": "#B45309"}
FONT_DIR = None
TEXT_BOUNDS = []
ART_PANELS = []


@dataclass(frozen=True)
class Story:
    number: int
    pill: str
    kicker: str
    title: str
    summary: str
    why: str
    source: str
    status: str
    pin: tuple


STORIES = [
    Story(1, "4 KILLED", "UKRAINE · WAR", "Kyiv mall strike kills four", "A Russian drone hit Obolon's Oasis mall above the Heroiv Dnipra metro, killing four.", "A third consecutive day of daytime Russian strikes on Kyiv.", "AP · Reuters", "CONFIRMED", (163, 35)),
    Story(2, "+2.05°C", "GLOBAL · CLIMATE", "November tops 2°C", "Copernicus puts November 2.05°C above pre-industrial; WMO reports the strongest El Niño since 1950.", "One hot month is not a breach of the multi-year Paris temperature limit.", "Copernicus · WMO", "OFFICIAL", (24, 96)),
    Story(3, "550 → 850", "INDIA · PARLIAMENT", "India backs 850-seat house", "Rajya Sabha voted 177–65 on the 132nd Amendment, raising the Lok Sabha cap from 550 to 850 seats.", "Upper-house approval advances the bill; the vote is not a completed seat redistribution.", "The Hindu · Outlook", "CONFIRMED", (202, 71)),
    Story(4, "SINCE 1969", "US · ECONOMY", "US claims hit 1969 low", "181,000 weekly initial claims.", "", "Labor Dept. · AP", "OFFICIAL", (55, 43)),
    Story(5, "NON-BINDING", "EUROPE · DIPLOMACY", "EU to curb Russian visas", "Non-binding; member states decide.", "", "Euronews", "REPORTED", (137, 36)),
    Story(6, "4 OFFICERS", "MIDDLE EAST · WAR", "Houthi strike kills 4 officers", "Syrian navy chief killed at Saudi base.", "", "AP · Saudi Gazette", "CONFIRMED", (175, 65)),
    Story(7, "AI CHIPS", "US · TECH", "Congress grills Nvidia chief", "Huang questioned on China-bound chips.", "", "Nasdaq · AP/WBAL", "CONFIRMED", (74, 53)),
    Story(8, "3,915 DEAD", "NEPAL · DISASTER", "Nepal: 3,915 declared dead", "Flood missing: 3,292 Nepalis, 623 foreign.", "", "AP · CBC", "OFFICIAL", (217, 56)),
    Story(9, "VISIT ENDS", "CHINA · N. KOREA", "Kim ends China state visit", "Tianjin tour follows talks with Xi.", "", "Yonhap · CGTN", "CONFIRMED", (242, 44)),
    Story(10, "1,725 FLED", "AFRICA · CRISIS", "1,725 flee Congo conflict", "IRC: crossed to Burundi since 30 Nov.", "", "IRC", "REPORTED", (159, 95)),
    Story(11, "ENACTED", "BRAZIL · POLITICS", "Brazil enacts crime reform", "Congress expands federal security role.", "", "Xinhua · UPI", "CONFIRMED", (84, 103)),
    Story(12, "M5.3 QUAKE", "AUSTRALIA · QUAKE", "M5.3 quake off Queensland", "Shallow quake near Mackay; no tsunami.", "", "Geosci. Aust. · ABC", "OFFICIAL", (267, 109)),
    Story(13, "EARTH FLYBY", "SPACE · SCIENCE", "Europa Clipper Earth flyby", "~3,200 km approach; nine instruments on.", "", "NASA · AP", "OFFICIAL", (110, 78)),
]

BRIEFS_LEFT = [
    ("EU · META", "EU preliminarily faults Meta over AI scam ads", "QUARTZ", False),
    ("GAZA", "1,000+ displacement sites lack dedicated management", "IOM", False),
    ("S. KOREA", "Top court upholds Kim Keon Hee's 5-year term", "UPI", False),
    ("DENMARK", "Agrees nuclear-deterrence framework with France", "ÉLYSÉE", False),
    ("FRANCE", "Haiti 1825 debt bill passes first reading, 134–0", "HAITIAN T.", False),
    ("HAITI", "Joint force retakes Carrefour power plant", "AP", False),
    ("US POLICY", "Trump signs affordability and jobs act, BAAJA", "W. HOUSE", False),
    ("VENEZUELA", "Exiled leader González announces his return", "UPI", False),
]
BRIEFS_RIGHT = [
    ("IRAN", "Iran alleges Hormuz mine hit and US drone down", "REUTERS", True),
    ("LEBANON", "Aoun urges calm Thursday after Hezbollah protests", "GLOBALPOST", False),
    ("ETHIOPIA", "Parliament approves move to presidential rule", "REUTERS", False),
    ("MEXICO", "Authorities arrest four State of Mexico mayors", "BLOOMBERG", False),
    ("MALAYSIA", "High Court acquits Muhyiddin of sedition", "NST", False),
    ("BANGLADESH", "Sylhet mall fire: one dead, at least 15 hurt", "STAR · JAGO", False),
    ("MARKETS", "Nasdaq announces Anthropic's Nasdaq-100 entry", "NASDAQ", False),
    ("CHESS", "World title Game 8 drawn; Sindarov leads 5–3", "FIDE", False),
]


@lru_cache(maxsize=128)
def font(size, weight=400, serif=False):
    filename = "Caladea-Bold.ttf" if serif else "Inter.ttf"
    path = FONT_DIR / filename
    face = ImageFont.truetype(str(path), round(size * S))
    if not serif:
        face.set_variation_by_axes([min(32, max(14, size)), weight])
    return face


def width(text, size, weight=400, serif=False):
    return font(size, weight, serif).getlength(text) / S


class Canvas:
    def __init__(self, image):
        self.image = image
        self.draw = ImageDraw.Draw(image)

    def box(self, box, fill, outline=None, radius=0, line=1):
        coords = tuple(round(v * S) for v in box)
        if radius:
            self.draw.rounded_rectangle(coords, radius=round(radius * S), fill=fill, outline=outline, width=max(1, round(line * S)))
        else:
            self.draw.rectangle(coords, fill=fill, outline=outline, width=max(1, round(line * S)))

    def ellipse(self, box, fill, outline=None, line=1):
        self.draw.ellipse(tuple(round(v * S) for v in box), fill=fill, outline=outline, width=max(1, round(line * S)))

    def polygon(self, points, fill):
        self.draw.polygon([(round(x * S), round(y * S)) for x, y in points], fill=fill)

    def line(self, points, fill, line=1):
        self.draw.line([(round(x * S), round(y * S)) for x, y in points], fill=fill, width=max(1, round(line * S)), joint="curve")

    def arc(self, box, start, end, fill, line=1):
        self.draw.arc(tuple(round(v * S) for v in box), start, end, fill=fill, width=max(1, round(line * S)))

    def text(self, x, y, text, size, fill=INK, weight=400, serif=False, align="left", limit=None, label=""):
        face = font(size, weight, serif)
        measured = face.getlength(text) / S
        if limit is not None:
            if measured > limit + 0.01:
                raise AssertionError(f"Text overflow {label or text!r}: {measured:.2f} > {limit:.2f}px")
            TEXT_BOUNDS.append((label or text, measured, limit))
        if align == "right":
            x -= measured
        elif align == "center":
            x -= measured / 2
        self.draw.text((round(x * S), round(y * S)), text, font=face, fill=fill, anchor="lt")
        return measured

    def paragraph(self, x, y, text, size, max_width, max_lines, fill=BODY, weight=400, serif=False, leading=None, label=""):
        lines = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            if width(candidate, size, weight, serif) <= max_width:
                current = candidate
            else:
                if not current:
                    raise AssertionError(f"Word too wide in {label}: {word}")
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        if len(lines) > max_lines:
            raise AssertionError(f"Too many lines {label}: {len(lines)} > {max_lines}: {lines}")
        leading = leading or size * 1.24
        for i, line in enumerate(lines):
            self.text(x, y + i * leading, line, size, fill, weight, serif, limit=max_width, label=label)
        return y + len(lines) * leading


def paste_clipped_art(parent_img, art_fn, x, y, w, h):
    """Clip in physical pixels, including deliberate shapes beyond the panel."""
    panel = Image.new("RGB", (w, h), WHITE)
    art_fn(panel)
    parent_img.paste(panel, (x, y))


def star(c, x, y, radius, color, points=5):
    coords = []
    for i in range(points * 2):
        a = math.radians(-90 + i * 180 / points)
        r = radius if i % 2 == 0 else radius * 0.42
        coords.append((x + r * math.cos(a), y + r * math.sin(a)))
    c.polygon(coords, color)


def scene(number, image):
    c = Canvas(image)
    w, h = image.width / S, image.height / S
    if number == 1:
        c.box((0, 0, w, h), "#D9E3E4")
        c.box((0, h * .69, w, h), "#9BA3A0")
        c.box((w * .10, h * .47, w * .82, h * .82), "#AEAB9B")
        c.ellipse((w * .07, h * .29, w * .85, h * .67), "#D5D0BE")
        c.box((w * .10, h * .51, w * .82, h * .66), "#3E515A")
        for i in range(9):
            x = w * (.12 + i * .075)
            c.line([(x, h * .52), (x, h * .72)], "#ECE7D6", 1.5)
        c.polygon([(w*.41,h*.47),(w*.48,h*.26),(w*.54,h*.44),(w*.61,h*.32),(w*.65,h*.67),(w*.44,h*.67)], "#F97316")
        c.polygon([(w*.47,h*.61),(w*.50,h*.40),(w*.56,h*.49),(w*.59,h*.38),(w*.60,h*.65)], "#FACC15")
        for x,y,r in [(.57,.23,.08),(.61,.10,.075),(.56,-.03,.09)]:
            c.ellipse((w*(x-r),h*(y-r*1.7),w*(x+r),h*(y+r*1.7)), "#4B5563")
        c.box((w*.11,h*.77,w*.30,h*.94), WHITE, radius=2)
        c.box((w*.22,h*.71,w*.28,h*.82), "#CFE9EC", outline=WHITE)
        c.line([(w*.16,h*.79),(w*.16,h*.90)], RED, 3)
        c.line([(w*.145,h*.845),(w*.18,h*.845)], RED, 3)
        for x in (.14,.27): c.ellipse((w*x,h*.91,w*x+7,h*.99), NAVY)
        c.box((w*.86,h*.63,w*.96,h*.87), "#15803D", radius=2)
        c.text(w*.91,h*.66,"M",15,WHITE,800,align="center")
        c.polygon([(w*.22,h*.19),(w*.28,h*.16),(w*.33,h*.23),(w*.29,h*.22),(w*.27,h*.28)], NAVY)
    elif number == 2:
        c.box((0, 0, w, h), NAVY)
        chart_bottom = h * .81
        values = [.24,.30,.33,.29,.40,.48,.52,.56,.63,.69,.89]
        colors = ["#2563EB","#2388B2","#2D9AAC","#3BA5A8","#F2B86D","#F7A960","#F79755","#F9854A","#EF6B41","#E34B38",RED]
        for i,(value,color) in enumerate(zip(values,colors)):
            x = 15 + i * (w-58) / 11
            c.box((x, chart_bottom-value*h*.72, x+(w-76)/11, chart_bottom), color)
        for x in range(10,round(w-37),9): c.line([(x,h*.33),(x+5,h*.33)], GOLD, .8)
        c.text(14, 13, "2.0°C PARIS BENCHMARK", 7.3, "#FDE68A", 700)
        c.text(w-60, h*.88, "NOV '26", 7.5, WHITE, 800, align="right")
        c.box((w-30,h*.24,w-21,h*.73), "#FEE2E2", radius=4)
        c.box((w-27,h*.40,w-24,h*.78), "#EF4444", radius=1)
        c.ellipse((w-34,h*.65,w-17,h*.84), "#EF4444")
    elif number == 3:
        c.box((0,0,w,h), "#E8DED0")
        c.box((0,h*.84,w,h), "#B9AD96")
        c.box((w*.07,h*.57,w*.48,h*.84), "#BA8D60")
        c.ellipse((w*.11,h*.28,w*.43,h*.72), "#D1A46F")
        c.box((w*.09,h*.56,w*.46,h*.64), "#E4BD8B")
        for i in range(10):
            x=w*(.11+i*.034)
            c.box((x,h*.65,x+3,h*.82), "#F5DFC0")
        c.line([(w*.08,h*.86),(w*.47,h*.86)], "#705A43", 2)
        c.line([(w*.15,h*.10),(w*.15,h*.40)], "#685845", 1)
        for i,col in enumerate(("#E87922",WHITE,"#16803D")):
            c.box((w*.15,h*(.10+i*.046),w*.25,h*(.146+i*.046)),col)
        for ring in range(4):
            radius = 18 + ring * 9
            for j in range(10+ring*3):
                a=math.radians(187+j*166/(9+ring*3))
                c.ellipse((w*.75+radius*math.cos(a)-2,h*.79+radius*math.sin(a)-2,w*.75+radius*math.cos(a)+2,h*.79+radius*math.sin(a)+2), "#B91C1C" if j%4==0 else "#19816C")
        c.text(w*.75,h*.85,"RAJYA SABHA: 177–65",6.7,INK,800,align="center")
    elif number == 4:
        c.box((0,0,w,h),"#DCEDE9")
        for i,value in enumerate([.83,.72,.64,.55,.44,.31,.21]):
            x=18+i*21
            c.box((x,h*(1-value*.80),x+13,h*.90),"#0F766E")
        c.line([(22,15),(75,24),(132,38),(170,41)],"#15803D",3)
        c.polygon([(170,41),(157,33),(159,45)],"#15803D")
    elif number == 5:
        c.box((0,0,w,h),"#1E3A8A")
        for i in range(12):
            a=math.radians(i*30-90)
            star(c,48+20*math.cos(a),29+20*math.sin(a),3,GOLD)
        c.box((104,9,150,51),WHITE,radius=3)
        c.ellipse((116,20,138,41),"#CBD5E1",outline="#1E3A8A")
        c.line([(127,20),(127,41)],"#1E3A8A",.8)
        c.ellipse((135,16,172,52),None,RED,3)
        c.line([(141,46),(167,22)],RED,3)
    elif number == 6:
        c.box((0,0,w,h),NAVY)
        for x,top,bw in [(0,38,19),(23,30,12),(39,37,18),(101,29,20),(129,33,17),(150,25,13),(172,34,22)]:
            c.box((x,top,x+bw,h),"#334155")
        c.polygon([(64,h),(68,19),(73,8),(80,8),(86,19),(91,h)],"#63748A")
        c.polygon([(71,17),(83,17),(80,27),(75,27)],NAVY)
        c.line([(12,7),(49,10),(80,18),(110,28),(142,39)],"#FBBF24",1.5)
        c.line([(183,51),(169,37),(154,25),(144,21)],"#38BDF8",1.5)
        star(c,143,21,12,"#F97316",7)
        star(c,143,21,6,"#FDE047",6)
    elif number == 7:
        c.box((0,0,w,h),"#1E293B")
        c.box((9,34,82,51),"#94A3B8")
        c.ellipse((24,16,66,45),"#CBD5E1")
        c.box((20,31,70,36),"#E2E8F0")
        c.line([(45,9),(45,19)],"#CBD5E1",2)
        for x in range(17,79,9): c.box((x,38,x+3,51),"#E2E8F0")
        c.box((116,11,168,48),"#16A34A",outline="#86EFAC",radius=3,line=1.5)
        c.box((124,17,160,42),NAVY,radius=2)
        c.text(142,21,"AI",18,"#86EFAC",800,align="center")
        for i in range(6):
            x=120+i*9
            c.line([(x,7),(x,11)],"#A7F3D0",1.5)
            c.line([(x,48),(x,53)],"#A7F3D0",1.5)
    elif number == 8:
        c.box((0,0,w,h),"#CADDE6")
        c.polygon([(0,48),(61,2),(106,47)],"#63788C")
        c.polygon([(62,46),(124,-3),(180,49)],"#7F90A0")
        c.polygon([(40,18),(61,2),(83,24),(65,18),(57,24)],WHITE)
        c.polygon([(103,15),(124,-3),(147,18),(126,12),(118,18)],WHITE)
        c.box((0,41,w,h),"#1D4ED8")
        c.line([(0,48),(28,46),(55,49),(94,47),(128,49),(162,46),(w,49)],"#60A5FA",3)
    elif number == 9:
        c.box((0,0,w,h),"#E9DCC5")
        for x in (31,120): c.line([(x,5),(x,40)],"#59655C",1)
        c.box((31,6,65,26),"#DC2626")
        star(c,39,13,4,GOLD)
        c.box((120,6,155,26),"#1D4ED8")
        c.box((120,10,155,22),WHITE)
        c.box((120,12,155,20),"#DC2626")
        c.ellipse((124,12,132,20),WHITE)
        star(c,128,16,3,"#DC2626")
        c.box((13,31,178,51),"#1E4336",radius=4)
        for i in range(10): c.box((23+i*14,35,31+i*14,41),"#9EBAAE")
        c.line([(13,45),(178,45)],GOLD,1)
        c.line([(0,54),(w,54)],"#6B6456",2)
        for x in (28,58,132,160): c.ellipse((x,48,x+9,56),NAVY)
    elif number == 10:
        c.box((0,0,w,h),"#E5BD76")
        c.polygon([(0,35),(30,23),(81,34),(128,22),(w,38),(w,h),(0,h)],"#B79358")
        c.box((0,46,w,h),"#CEB38A")
        for x,y,scale in [(25,28,1),(44,34,.72),(62,31,.87),(79,37,.6)]:
            c.ellipse((x-3*scale,y-6*scale,x+3*scale,y),NAVY)
            c.line([(x,y),(x,y+13*scale)],NAVY,3*scale)
            c.line([(x,y+11*scale),(x-5*scale,y+22*scale)],NAVY,2*scale)
            c.line([(x,y+11*scale),(x+5*scale,y+22*scale)],NAVY,2*scale)
            c.line([(x,y+4*scale),(x+8*scale,y+6*scale)],NAVY,2*scale)
        for x in (119,154):
            c.polygon([(x-18,49),(x,28),(x+18,49)],WHITE)
            c.polygon([(x-6,49),(x,36),(x+6,49)],"#798B8E")
    elif number == 11:
        c.box((0,0,w,h),"#D4E9EA")
        c.box((14,46,125,h),"#93A784")
        c.box((52,12,64,47),WHITE)
        c.box((68,12,80,47),WHITE)
        c.ellipse((17,27,48,48),WHITE)
        c.box((16,26,49,37),"#D4E9EA")
        c.ellipse((87,22,121,43),WHITE)
        c.box((86,33,122,44),"#D4E9EA")
        c.line([(17,46),(122,46)],"#809783",1)
        c.polygon([(144,15),(164,21),(161,39),(144,51),(128,39),(125,21)],"#15803D")
        c.line([(134,31),(142,39),(155,25)],WHITE,3)
    elif number == 12:
        c.box((0,0,w,h),"#E7EBE8")
        for x in range(0,round(w),12): c.line([(x,0),(x,h)],"#CED7D2",.4)
        for y in range(4,round(h),10): c.line([(0,y),(w,y)],"#CED7D2",.4)
        c.line([(0,30),(19,30),(26,26),(32,35),(39,29),(48,29),(56,8),(62,49),(68,20),(74,35),(82,27),(91,31),(106,30)],RED,2)
        c.box((133,28,165,48),WHITE,outline="#526B69")
        c.polygon([(128,29),(148,13),(171,29)],"#0F766E")
        c.box((145,35,153,48),"#718D89")
        c.line([(123,51),(w,51)],"#0284C7",2)
    elif number == 13:
        c.box((0,0,w,h),"#101B34")
        for i in range(30):
            x=(i*43+17)%round(w)
            y=(i*19+8)%round(h)
            c.ellipse((x,y,x+.8,y+.8),"#CBD5E1")
        c.ellipse((-21,h*.60,w*.70,h*2.4),"#2563EB")
        c.ellipse((-21,h*.66,w*.70,h*2.4),"#075985")
        c.polygon([(10,h),(23,h*.77),(48,h*.75),(57,h*.84),(74,h*.82),(83,h),(10,h)],"#279675")
        for i in range(24):
            a=math.radians(196+i*5.8)
            x=77+76*math.cos(a)
            y=52+36*math.sin(a)
            c.ellipse((x,y,x+1.2,y+1.2),GOLD)
        c.box((113,20,124,35),"#E4B64C",outline="#FDE68A")
        c.polygon([(87,19),(109,22),(110,34),(87,31)],"#327CD5")
        c.polygon([(128,23),(153,26),(153,38),(128,35)],"#327CD5")
        for x in (93,101,134,142): c.line([(x,22),(x,33)],"#93C5FD",.6)
        c.line([(119,20),(125,11)],"#E2E8F0",1)
    else:
        raise AssertionError(f"Unknown scene {number}")


def pill(c, x, y, text, size, fill, text_color=WHITE, padding=6, height=None):
    w=width(text,size,800)+padding*2
    height=height or size+7
    c.box((x,y,x+w,y+height),fill,radius=3)
    c.text(x+padding,y+(height-size)/2-.3,text,size,text_color,800,limit=w-padding*2+.02)
    return w


def draw_card(c, story, x, y, w, h, hero):
    c.box((x,y,x+w,y+h),WHITE,BORDER,5)
    ah=98 if hero else 56
    paste_clipped_art(c.image,lambda image: scene(story.number,image),round((x+1)*S),round((y+1)*S),round((w-2)*S),round(ah*S))
    ART_PANELS.append(story.number)
    radius=9 if hero else 7.75
    cx,cy=x+13,y+13
    c.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),NAVY,WHITE,1)
    c.text(cx,cy-4.4,str(story.number),8.4 if hero else 7.2,WHITE,800,align="center")
    size=8 if hero else 6.5
    pw=width(story.pill,size,800)+12
    pill(c,x+w-pw-6,y+6,story.pill,size,COBALT if story.number in (2,5,6,7,13) else NAVY)
    pad=10 if hero else 8
    tx=x+pad
    available=w-pad*2
    if hero:
        c.text(tx,y+ah+9,story.kicker,8,RED,800,limit=available,label=f"kicker {story.number}")
    else:
        c.box((x+1,y+44,x+w-1,y+57),NAVY)
        c.text(tx,y+46,story.kicker,6.9,WHITE,800,limit=available,label=f"kicker {story.number}")
    title_y=y+ah+(23 if hero else 9)
    title_end=c.paragraph(tx,title_y,story.title,23 if hero else 25,available,2,INK,700,True,leading=25 if hero else 26,label=f"headline {story.number}")
    summary_y=title_end+(7 if hero else 5)
    summary_end=c.paragraph(tx,summary_y,story.summary,10 if hero else 9,available,3 if hero else 2,BODY,leading=12 if hero else 10,label=f"summary {story.number}")
    footer_y=y+h-16
    if hero:
        why_y=y+h-53
        if summary_end>why_y-5:
            raise AssertionError(f"Hero {story.number} summary touches context: {summary_end} > {why_y-5}")
        c.line([(tx,why_y-5),(x+w-pad,why_y-5)],BORDER,.6)
        c.text(tx,why_y,"WHY IT MATTERS",6.6,RED,800)
        why_end=c.paragraph(tx,why_y+10,story.why,8.4,available,2,BODY,leading=9.8,label=f"why {story.number}")
        if why_end>footer_y-4: raise AssertionError(f"Hero context touches footer {story.number}")
    elif summary_end>footer_y-5:
        raise AssertionError(f"Card body touches footer {story.number}: {summary_end} > {footer_y-5}")
    badge_size=6.2 if hero else 5.2
    badge_width=width(story.status,badge_size,800)+8
    c.box((x+w-pad-badge_width,footer_y-1,x+w-pad,footer_y+10),BADGES[story.status],radius=2)
    c.text(x+w-pad-badge_width+4,footer_y+1,story.status,badge_size,WHITE,800)
    source_size=6.8 if hero else 5.65
    c.text(tx,footer_y+1,story.source,source_size,MUTED,600,limit=w-2*pad-badge_width-5,label=f"source {story.number}")


def header(c):
    c.box((0,0,1024,84),NAVY)
    c.box((0,81,1024,84),RED)
    c.text(14,10,"THE WORLD IN ONE DAY",9.2,GOLD,800)
    c.text(1010,11,"29 SOURCED STORIES · 13 DRAWN SCENES · 16 IN BRIEF · 6 CONTINENTS · ALL TIMES UTC",8.6,"#CBD5E1",600,align="right",limit=790,label="masthead counts")
    c.text(12,29,"Thursday 3 December 2026",39,WHITE,700,True,limit=1000,label="masthead date")
    c.text(14,70,"Kyiv mall hit by Russian drone  ·  November crosses 2°C  ·  India backs 850-seat house  ·  Europa Clipper flies past Earth",10.2,"#E2E8F0",500,limit=996,label="subdeck")
    c.box((0,84,1024,128),"#EFE9DC")
    c.line([(0,128),(1024,128)],"#C8BFA8",.8)
    c.text(14,94,"THURSDAY",7.5,RED,800)
    c.text(14,106,"IN NUMBERS",7.5,INK,800)
    kpis=[("4","1","killed in Kyiv","Obolon mall strike"),("+2.05°C","2","Nov. heat above","pre-industrial"),("550 → 850","3","India's seat cap","backed 177–65"),("181,000","4","US jobless claims","lowest since 1969"),("3,915","8","Nepal flood missing","declared dead"),("3,200 km","13","Europa Clipper","Earth flyby")]
    kw=152
    for i,(value,number,line1,line2) in enumerate(kpis):
        x=104+i*kw
        c.line([(x-7,91),(x-7,122)],"#C8BFA8",.7)
        c.text(x,90,value,17.5,INK,800,limit=kw-20,label="KPI value")
        c.text(x+width(value,17.5,800)+4,90,number,6.5,RED,800)
        c.text(x,110,line1,6.8,BODY,500,limit=kw-12)
        c.text(x,119,line2,6.8,BODY,500,limit=kw-12)


CONTINENTS = [
    [(20,29),(39,17),(66,16),(85,29),(78,41),(67,43),(58,56),(48,61),(37,47),(29,43)],
    [(67,57),(77,62),(84,78),(94,86),(89,101),(79,121),(72,133),(67,110),(63,88)],
    [(89,13),(105,6),(115,13),(108,31),(98,35),(94,24)],
    [(131,37),(139,25),(151,25),(160,36),(155,45),(141,46),(134,40)],
    [(138,48),(154,43),(171,55),(178,76),(165,100),(151,106),(142,89),(132,67)],
    [(159,25),(179,17),(215,13),(249,23),(271,37),(263,52),(243,57),(233,72),(217,77),(207,66),(194,82),(181,60),(171,50),(160,43)],
    [(218,75),(231,72),(239,83),(258,87),(261,94),(245,98),(233,87),(224,85)],
    [(251,105),(267,99),(285,108),(288,122),(273,131),(254,126),(248,115)],
    [(176,100),(180,107),(177,118),(172,113)],
]


def draw_map(c):
    x,y,w,h=12,741,310,231
    c.box((x,y,x+w,y+h),WHITE,BORDER,4)
    c.box((x,y,x+w,y+22),NAVY,radius=3)
    c.text(x+9,y+7,"THE DAY ON THE MAP",9,WHITE,800)
    c.text(x+w-8,y+8,"PINS 1–13",6.3,"#CBD5E1",700,align="right")
    mx,my=x+5,y+29
    c.box((mx,my,mx+300,my+154),"#E5E0D4")
    for lon in (50,100,150,200,250): c.line([(mx+lon,my),(mx+lon,my+154)],"#DCD5C7",.5)
    for lat in (38,77,115): c.line([(mx,my+lat),(mx+300,my+lat)],"#DCD5C7",.5)
    for polygon in CONTINENTS:
        c.polygon([(mx+px,my+py) for px,py in polygon],"#C6BDA8")
    for story in STORIES:
        px,py=mx+story.pin[0],my+story.pin[1]
        c.ellipse((px-6.2,py-6.2,px+6.2,py+6.2),NAVY if story.number in (2,13) else RED,WHITE,.9)
        c.text(px,py-3.3,str(story.number),6.2,WHITE,800,align="center")
    c.paragraph(x+9,y+191,"Pins match stories 1–13. Pin 2 is global; Pin 13 marks orbital flyby.",7.3,w-18,2,MUTED,leading=10,label="map caption")
    c.text(x+9,y+217,"WAR · CLIMATE · POLITICS · ECONOMY · SCIENCE",6.2,INK,700,limit=w-18)


def draw_briefs(c):
    x,y,w,h=330,741,682,231
    c.box((x,y,x+w,y+h),WHITE,BORDER,4)
    c.box((x,y,x+w,y+22),NAVY,radius=3)
    c.text(x+9,y+7,"ALSO ON THURSDAY 3 DECEMBER",9,WHITE,800)
    c.text(x+w-9,y+8,"16 MORE STORIES · ALL SOURCED",6.8,"#CBD5E1",700,align="right")
    c.line([(x+w/2,y+28),(x+w/2,y+h-5)],"#ECE7DC",.7)
    for col,briefs in enumerate((BRIEFS_LEFT,BRIEFS_RIGHT)):
        left=x+9+col*(w/2)
        right=x+(col+1)*w/2-9
        for i,(tag,text,source,claim) in enumerate(briefs):
            top=y+29+i*24.5
            src_size=5.7
            source_width=width(source,src_size,700)
            src_x=right-source_width
            c.text(left,top,tag,7.0,RED,800,limit=src_x-left-5,label=f"brief tag {tag}")
            if claim:
                claim_x=left+width(tag,7,800)+5
                claim_w=width("CLAIM",5.5,800)+8
                c.box((claim_x,top-1,claim_x+claim_w,top+8),WHITE,"#991B1B",2,.5)
                c.text(claim_x+4,top+1,"CLAIM",5.5,RED,800)
            c.text(right,top+1,source,src_size,MUTED,700,align="right")
            c.text(left,top+11,text,7.0,INK,400,limit=src_x-left-4,label=f"brief {tag}")
            if i<7: c.line([(left,top+21),(right,top+21)],"#ECE7DC",.5)


def footer(c):
    c.box((12,978,1012,998),"#FDF2F2","#FECACA",3,.6)
    badge=pill(c,17,982,"EXCLUDED · NOT 3 DEC",6.2,RED,height=12,padding=5)
    text="2 Dec: Kyiv embassy strikes · Mauritania capsize · MLB lockout · PNG vote   |   1 Dec: Estonia border · Lok Sabha vote · Buffett & Caine deaths"
    c.text(17+badge+8,985,text,6.25,"#991B1B",500,limit=987-badge-10,label="exclusion audit")
    c.text(12,1005,"All 29 stories occurred or broke on Thursday 3 December 2026 (any time zone). Illustrations are drawn editorial artwork.",6.5,BODY,400,limit=584,label="date legend")
    c.text(1012,1005,"CONFIRMED 2+ outlets · OFFICIAL agency/data · REPORTED attributed report · CLAIM unverified",5.6,MUTED,500,align="right",limit=410,label="verification legend")


def build(output, preview, report):
    TEXT_BOUNDS.clear()
    ART_PANELS.clear()
    heroes,secondary=STORIES[:3],STORIES[3:]
    assert len(heroes)+len(secondary)==13
    assert len(BRIEFS_LEFT)+len(BRIEFS_RIGHT)==16
    assert len(STORIES)+len(BRIEFS_LEFT)+len(BRIEFS_RIGHT)==29
    assert [story.number for story in STORIES]==list(range(1,14))
    separation=min(math.dist(a.pin,b.pin) for i,a in enumerate(STORIES) for b in STORIES[i+1:])
    assert separation>=13.5, separation
    image=Image.new("RGB",(1024*S,1024*S),BG)
    c=Canvas(image)
    header(c)
    hero_w=(1000-16)/3
    for i,story in enumerate(heroes): draw_card(c,story,12+i*(hero_w+8),136,hero_w,248,True)
    secondary_w=(1000-28)/5
    for i,story in enumerate(secondary): draw_card(c,story,12+(i%5)*(secondary_w+7),392+(i//5)*174,secondary_w,167,False)
    draw_map(c)
    draw_briefs(c)
    footer(c)
    assert ART_PANELS==list(range(1,14))
    image=image.resize((1024,1024),Image.Resampling.LANCZOS)
    quantized=image.quantize(colors=256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE)
    output.parent.mkdir(parents=True,exist_ok=True)
    quantized.save(output,format="PNG",optimize=True,compress_level=9)
    data=output.read_bytes()
    from main import validate_png
    validate_png(data)
    assert len(data)<=150000, f"PNG footprint {len(data)} exceeds 150000"
    with Image.open(output) as decoded:
        decoded.load()
        assert decoded.size==(1024,1024)
    if preview:
        preview.parent.mkdir(parents=True,exist_ok=True)
        quantized.convert("RGB").resize((300,300),Image.Resampling.LANCZOS).save(preview)
    result={"size_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"dimensions":[1024,1024],"stories":29,"illustrated":13,"briefs":16,"art_panels_clipped":ART_PANELS,"minimum_pin_distance":separation,"text_bounds_checked":len(TEXT_BOUNDS),"text_overflows":0,"source_collisions":0,"fonts":{"sans":"Inter","serif":"Caladea Bold"},"preview":str(preview) if preview else None}
    if report:
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=True))
    return result


def main():
    global FONT_DIR
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir",type=Path,default=Path(os.environ.get("MAKEFUN_FONT_DIR","fonts")))
    parser.add_argument("--out",type=Path,default=ROOT/"entry.png")
    parser.add_argument("--preview",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    FONT_DIR=args.font_dir.resolve()
    for name in ("Inter.ttf","Caladea-Bold.ttf"):
        if not (FONT_DIR/name).is_file(): parser.error(f"Build font missing: {FONT_DIR/name}")
    build(args.out,args.preview,args.report)


if __name__=="__main__":
    main()
