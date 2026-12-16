"""Vietnamese search concepts, audience and question focus. No diagnosis inference."""

import re
from dataclasses import dataclass


TOPICS = {
    "đau đầu gối": ("đau khớp gối", "nhức đầu gối", "đau gối"),
    "đau đầu": ("nhức đầu", "đau nhức đầu", "đau ở đầu"),
    "đau nửa đầu": ("migraine", "đau một bên đầu"),
    "chóng mặt": ("choáng váng", "hoa mắt chóng mặt"),
    "giấc ngủ": ("ngủ ngon", "ngủ không ngon", "mất ngủ", "khó ngủ", "khó đi vào giấc ngủ",
                 "ngủ kém", "ngủ chập chờn", "không ngủ được", "trằn trọc", "ngủ không sâu giấc",
                 "không thể ngủ", "không tài nào ngủ được", "ngủ không được", "khó vào giấc"),
    "rụng tóc": ("tóc rụng", "rụng nhiều tóc", "tóc bị rụng", "tóc tôi rụng"),
    "tăng huyết áp": ("cao huyết áp", "cao máu", "huyết áp cao", "huyết áp tăng", "tăng xông",
                     "huyết áp rất cao", "huyết áp lên cao"),
    "huyết áp thấp": ("tụt huyết áp", "huyết áp tụt"),
    "huyết áp": (),
    "thuốc hạ huyết áp": ("thuốc huyết áp", "thuốc điều trị tăng huyết áp"),
    "đái tháo đường": ("tiểu đường", "đtđ", "đái đường"),
    "đường huyết": ("đường trong máu", "đường máu", "glucose máu"),
    "mỡ máu": ("lipid máu", "mỡ trong máu"),
    "tim mạch": ("tim và mạch máu", "trái tim và mạch máu"),
    "đột quỵ": ("tai biến mạch máu não",),
    "đau ngực": ("tức ngực", "đau tức ngực"),
    "khó thở": ("hụt hơi", "thở khó"),
    "sốt": ("lên cơn sốt", "nóng sốt", "phát sốt", "sốt cao"),
    "sốt xuất huyết": ("sốt dengue", "sốt xuất huyết dengue"),
    "sốt phát ban": (),
    "sốt rét": (),
    "tay chân miệng": ("chân tay miệng",),
    "cảm cúm": ("cúm",),
    "viêm họng": (),
    "đau họng": ("rát họng", "đau rát họng"),
    "hen phế quản": ("hen suyễn",),
    "viêm phổi": (),
    "viêm phế quản": (),
    "ho khan": ("ho không đờm",),
    "ho có đờm": ("ho đờm", "ho có đàm"),
    "ho": (),
    "đau dạ dày": ("đau bao tử", "đau ở dạ dày"),
    "viêm loét dạ dày": ("viêm loét bao tử", "loét dạ dày", "loét bao tử"),
    "trào ngược dạ dày": ("trào ngược bao tử", "gerd"),
    "đau bụng": ("đau vùng bụng", "đau quặn bụng"),
    "đầy hơi": ("chướng bụng", "đầy bụng"),
    "tiêu chảy": ("tiêu lỏng", "đi ngoài phân lỏng", "đi ngoài nhiều lần", "ỉa chảy"),
    "táo bón": ("khó đi ngoài", "đi ngoài khó", "khó đại tiện"),
    "buồn nôn": ("buồn ói", "muốn ói"),
    "đau lưng": ("nhức lưng", "đau mỏi lưng"),
    "bong gân": ("bong gân chân",),
    "đau khớp": ("nhức khớp", "đau nhức khớp"),
    "ung thư vú": ("ung thư tuyến vú",),
    "co giật": ("lên cơn co giật",),
    "động kinh": (),
    "mụn": ("mụn trứng cá", "da mụn", "nổi mụn"),
    "chống nắng": ("kem chống nắng", "chống tia uv"),
    "khám thai": ("chăm sóc trước sinh", "đi khám thai", "khám tiền sản"),
    "sắt": ("viên sắt", "chất sắt"),
    "axit folic": ("acid folic", "vitamin b9", "a xít folic"),
    "canxi": ("calci", "calcium"),
    "chất xơ": ("chất xơ thực phẩm",),
    "vitamin c": ("vitamin c tự nhiên",),
    "tập thể dục": ("tập luyện thể dục", "vận động thể lực", "vận động thường xuyên", "tập thể thao"),
    "khát nhiều": ("khát liên tục", "khát nước liên tục", "hay khát nước"),
    "đi tiểu nhiều": ("tiểu nhiều", "đi tiểu thường xuyên", "đi tiểu liên tục"),
}

AUDIENCES = {
    "người cao tuổi": ("người già", "người lớn tuổi", "người cao niên", "ông bà", "ông nội",
                       "bà nội", "ông ngoại", "bà ngoại", "người có tuổi", "người già cả"),
    "trẻ sơ sinh": ("em bé mới sinh", "trẻ mới sinh", "bé sơ sinh", "bé mới sinh"),
    "trẻ em": ("trẻ nhỏ", "trẻ con", "em bé", "bé nhà tôi", "con nhỏ", "bé nhà mình", "bé", "trẻ"),
    "thai kỳ": ("mang thai", "bà bầu", "mẹ bầu", "có bầu", "có thai", "thai phụ", "thai kì", "mang bầu"),
    "sau sinh": ("sau khi sinh", "mới sinh con", "hậu sản"),
    "người lớn": ("người trưởng thành",),
}

PURPOSES = {
    "phòng ngừa": ("phòng bệnh", "ngăn ngừa", "phòng tránh", "giảm nguy cơ mắc", "giảm nguy cơ bị",
                   "làm sao để tránh", "dự phòng", "phòng chống", "giảm nguy cơ"),
    "nguyên nhân": ("tại sao", "vì sao", "lý do", "do đâu", "do nguyên nhân gì", "tại vì sao"),
    "triệu chứng": ("biểu hiện", "dấu hiệu", "dấu hiệu nhận biết"),
    "phát hiện": ("làm sao biết", "làm sao để biết", "nhận biết", "chẩn đoán", "cách biết"),
    "xét nghiệm": ("làm xét nghiệm",),
    "điều trị": ("chữa trị", "cách chữa", "cách trị", "chữa thế nào", "chữa bệnh"),
    "chăm sóc": ("chăm thế nào", "cách chăm", "nên làm gì", "phải làm gì", "xử trí", "xử lý thế nào"),
    "đi khám": ("đến bệnh viện",),
    "biến chứng": ("biến chứng lâu dài", "hậu quả lâu dài", "gây tổn thương"),
    "theo dõi": ("kiểm tra định kỳ", "kiểm tra thường xuyên", "bao lâu một lần", "mỗi lần khám"),
    "cấp cứu": ("đi khám ngay", "đến viện ngay", "đánh giá ngay", "đi viện ngay", "nguy hiểm đến tính mạng"),
    "dinh dưỡng": ("ăn uống", "chế độ ăn", "ăn gì", "nên ăn", "đủ chất", "kiêng ăn", "dưỡng chất"),
    "thực phẩm": ("món nào", "đồ ăn", "thức ăn", "món ăn"),
    "thay đổi lối sống": ("thói quen sinh hoạt", "thói quen ăn uống", "lối sống", "ăn uống và sinh hoạt"),
    "bổ sung": ("uống thêm", "ăn thêm"),
    "lợi ích": ("có lợi gì", "tác dụng", "công dụng"),
    "thời điểm": ("khi nào", "bao giờ", "lúc nào", "thời gian nào"),
    "lần đầu": ("lần đầu tiên", "đầu tiên"),
    "chi phí": ("bảng giá", "bao nhiêu tiền", "giá bao nhiêu", "hết bao nhiêu"),
    "tác dụng phụ": ("phản ứng phụ", "tác dụng không mong muốn"),
}

GROUPS = {**TOPICS, **AUDIENCES, **PURPOSES}
ALIASES = {phrase: key for key, aliases in GROUPS.items() for phrase in (key, *aliases)}
PHRASES = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) + r")\b")
NEGATION = re.compile(r"\b(?:không|chẳng|chưa|hết|không phải)(?: hề)?(?: bị| có| mắc| là| do| về| hỏi về| còn)?(?: bệnh)? $")
PREVENTION = re.compile(r"\b(?:làm sao|làm gì|thế nào|cách nào|để)(?: để)? không (?:bị |mắc )?(?:bệnh )?$")
FOCUS_MARKER = re.compile(r"\b(?:muốn hỏi|chỉ hỏi|quan tâm|lo nhất|vấn đề chính|nhưng|mà là|gần đây|dạo này|bây giờ|vì sao|tại sao)\b")
AGE = re.compile(r"\b(\d{1,3}) (tuổi|tháng tuổi)\b")
SUBTYPE = re.compile(r"\b(?:típ|type|tuýp|typ) ?([12])\b")


def normalized(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def concepts(text):
    words = normalized(text)
    keys = {ALIASES[match.group()] for match in PHRASES.finditer(words)}
    keys.update("típ " + match[1] for match in SUBTYPE.finditer(words))
    if "khám thai" in keys:
        keys.add("thai kỳ")
    if re.search(r"\b(?:giai đoạn đầu|trước sinh sớm|đầu thai kỳ|tháng đầu|tuần đầu)\b", words):
        keys.update(("thời điểm", "lần đầu"))
    if "trẻ sơ sinh" in keys:
        keys.add("trẻ em")
    if keys.intersection({"tăng huyết áp", "huyết áp thấp"}):
        keys.add("huyết áp")
    return keys


@dataclass(frozen=True)
class QueryIntent:
    text: str
    topics: tuple = ()
    audiences: tuple = ()
    purposes: tuple = ()
    excluded: tuple = ()
    subtype: str = ""
    context: tuple = ()

    def focus(self):
        return " ".join(filter(None, (*self.topics, self.subtype, *self.audiences, *self.purposes)))

    def variants(self):
        yield self.text
        if not self.topics and not (self.audiences and self.purposes):
            return
        terms = [self.focus()]
        for key in (*self.topics, *self.audiences):
            terms.extend(GROUPS[key][:2])
        expanded = " ".join(terms)
        if expanded != normalized(self.text):
            yield expanded

    def bonus(self, document, passage):
        if not (self.topics or self.audiences or self.excluded):
            return 0.0
        title = concepts(document["title"])
        body = concepts(passage)
        if document["category"] == "nguoi_cao_tuoi":
            body.add("người cao tuổi")

        def coverage(keys):
            return sum(1 if key in title else 0.55 if key in body else 0 for key in keys) / max(1, len(keys))

        score = 0.60 * coverage(self.topics) + 0.40 * coverage(self.audiences)
        score += 0.42 * coverage(self.purposes)
        score += 0.10 * coverage(self.context)
        if "chi phí" in title and self.purposes and "chi phí" not in self.purposes:
            score -= 0.45
        if self.subtype:
            score += 0.25 * coverage([self.subtype])
            if self.subtype not in title and title.intersection({"típ 1", "típ 2"}):
                score -= 0.35
        if self.audiences and not title.intersection(self.audiences):
            if title.intersection(AUDIENCES) and not ("trẻ sơ sinh" in self.audiences and "trẻ em" in title):
                score -= 0.4
        return score - 0.8 * coverage(self.excluded)

    def as_dict(self):
        return {"topics": self.topics, "audiences": self.audiences, "purposes": self.purposes,
                "context": self.context, "excluded": self.excluded, "subtype": self.subtype, "focus": self.focus()}


def analyze_query(text):
    if len(text) > 1000:
        return QueryIntent(text)
    words = normalized(re.sub(r"\bTHA\b", "tăng huyết áp", text))
    positive, excluded = {}, {}
    for match in PHRASES.finditer(words):
        phrase = match.group()
        key = ALIASES[phrase]
        if phrase == "bé" and words[:match.start()].endswith(("béo ", "nhỏ ", "cô ")):
            continue
        prefix = words[:match.start()]
        if PREVENTION.search(prefix):
            positive["phòng ngừa"] = match.start()
        elif NEGATION.search(prefix):
            excluded[key] = None
            continue
        positive[key] = match.start()
    for age in AGE.finditer(words):
        years = int(age[1]) / (12 if age[2] == "tháng tuổi" else 1)
        if 60 <= years <= 120:
            positive["người cao tuổi"] = None
        elif years < 16 and "trẻ sơ sinh" not in positive:
            positive["trẻ em"] = None
    if not positive.keys() & AUDIENCES.keys() and re.search(r"\b(?:bố|mẹ|cha|ba|má) (?:tôi|mình)\b", words):
        positive["người lớn"] = None
    if "tăng huyết áp" in positive or "huyết áp thấp" in positive:
        positive.pop("huyết áp", None)
    topics = tuple(key for key in positive if key in TOPICS)
    last_topic = max((positive[key] for key in topics), default=0)
    boundary = max((match.end() for match in FOCUS_MARKER.finditer(words, 0, last_topic)), default=0)
    main = tuple(key for key in topics if positive[key] >= boundary)
    context = tuple(key for key in topics if key not in main)
    audiences = tuple(key for key in positive if key in AUDIENCES)
    purposes = tuple(key for key in positive if key in PURPOSES)
    if not topics and not audiences and not excluded:
        return QueryIntent(text)
    if "khám thai" in topics and "thai kỳ" not in audiences:
        audiences += ("thai kỳ",)
    subtype = SUBTYPE.search(words) if "đái tháo đường" in main else None
    excluded = tuple(key for key in excluded if key not in positive)
    if excluded:
        words = PHRASES.sub(lambda match: "" if ALIASES[match.group()] in excluded else match.group(), words)
        text = " ".join(words.split()) or text
    return QueryIntent(text, main, audiences, purposes, excluded, f"típ {subtype[1]}" if subtype else "", context)
