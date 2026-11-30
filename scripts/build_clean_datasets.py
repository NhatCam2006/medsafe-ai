import csv
import glob
import json
import os
import re
import time
import unicodedata
from pathlib import Path

import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DAV_PATH = BASE_DIR / "data" / "raw" / "dav" / "dav_raw.jsonl"
RAW_DDINTER_GLOB = str(BASE_DIR / "data" / "raw" / "ddinter" / "*.csv")
CLEAN_DIR = BASE_DIR / "data" / "clean"

DAV_URL = "https://dichvucong.dav.gov.vn/api/services/app/soDangKy/GetAllPublicServerPaging"

HERBAL_EXTRACT_KEYWORDS = [
    "cao khô",
    "cao đặc",
    "cao lỏng",
    "cao mềm",
    "cao toàn phần",
    "dược liệu",
    "bột dược liệu",
    "dịch chiết",
    "extractum",
    "cao tô mộc",
    "tinh dầu",
]

HERBAL_WORD_PATTERN = re.compile(
    r"\b("
    r"radix|folium|folii|herba|cortex|rhizoma|fructus|semen|lignum|flos|"
    r"đương quy|thục địa|sinh địa|xuyên khung|bạch thược|xích thược|bạch truật|thương truật|"
    r"ích mẫu|ngưu tất|trần bì|hoài sơn|đảng sâm|nhân sâm|hoàng kỳ|phục linh|cát cánh|"
    r"đinh lăng|bạch quả|cam thảo|lạc tiên|diệp hạ châu|cà gai leo|kim tiền thảo|hà thủ ô|"
    r"ma hoàng|bán hạ|quế chi|nhục quế|hương phụ|sa nhân|mộc hương|mạch môn|thiên môn|"
    r"bách bộ|hoàng liên|hoàng cầm|hoàng bá|đan sâm|tam thất|trạch tả|sơn thù|mẫu đơn bì|"
    r"linh chi|ngưu hoàng|hoa ngũ sắc|tô mộc|đinh hương|mã đề|cà độc dược|nữ lang|"
    r"cây kế sữa|lô hội|nha đam|cúc la mã|bạch chỉ|phòng phong|độc hoạt|khương hoạt|"
    r"ngải cứu|bồ công anh|ké đầu ngựa|trinh nữ hoàng cung|tỳ bà diệp|kha tử|viễn chí|"
    r"toan táo nhân|long nhãn|kỷ tử|đại táo|đại hoàng|kim ngân hoa|liên kiều|sài hồ|"
    r"cát căn|huyền sâm|ngũ gia bì|thiên niên kiện|cốt toái bổ|tục đoạn|đỗ trọng|ba kích|"
    r"dâm dương hoắc|cẩu tích|tang ký sinh|hy thiêm|hoắc hương|tía tô|kinh giới|bạc hà|"
    r"thảo quyết minh|hạ khô thảo|bối mẫu|ô mai|sơn tra|nhân trần|uất kim|khương hoàng|"
    r"đào nhân|hồng hoa|nhũ hương|một dược|ginkgo|ginseng|silymarin|valerian|belladonna|"
    r"saw palmetto|chamomile|echinacea|hypericum|nghệ|gừng|tỏi"
    r")\b",
    flags=re.IGNORECASE,
)

# Verified DDInter botanical/herbal entries mapped from full hoat_chat_raw (incl. Latin in parentheses)
DDINTER_BOTANICAL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(bạch quả|ginkgo(?:\s+biloba)?|ginkoflavon)\b", re.I), "ginkgo biloba"),
    (re.compile(r"\b(cam thảo|licorice|glycyrrhiz\w*)\b", re.I), "licorice"),
    (re.compile(r"\b(nhân sâm|ginseng|panax\s+ginseng)\b", re.I), "ginseng"),
    (re.compile(r"\b(gừng|sinh khương|can khương|ginger|zingiber\w*)\b", re.I), "ginger"),
    (re.compile(r"\b(nghệ|khương hoàng|turmeric|curcum\w*)\b", re.I), "turmeric"),
    (re.compile(r"\b(tỏi|garlic|allium\s+sativum)\b", re.I), "garlic"),
    (re.compile(r"\b(cây kế sữa|silymarin|silybum\s+marianum|milk\s+thistle)\b", re.I), "milk thistle"),
    (re.compile(r"\b(nữ lang|valerian\w*)\b", re.I), "valerian"),
    (re.compile(r"\b(lô hội|nha đam|aloe\s+vera)\b", re.I), "aloe vera leaf"),
    (re.compile(r"\b(cúc la mã|chamomile|matricaria)\b", re.I), "chamomile"),
    (re.compile(r"\b(đinh hương|clove|syzygium\s+aromaticum|eugenia\s+caryophyllata)\b", re.I), "clove"),
    (re.compile(r"\b(mã đề|xa tiền tử|plantago)\b", re.I), "plantago seed"),
    (re.compile(r"\b(cà độc dược|belladonna|atropa\s+belladonna)\b", re.I), "belladonna"),
    (re.compile(r"\b(cọ lùn|saw\s+palmetto|serenoa\s+repens)\b", re.I), "saw palmetto"),
    (re.compile(r"\b(cúc tím|echinacea)\b", re.I), "echinacea"),
    (re.compile(r"\b(ban âu|st\.?\s*john'?s\s*wort|hypericum\s+perforatum)\b", re.I), "st. john's wort"),
]

CONTAINER_PREFIX_PATTERN = re.compile(
    r"\b(?:mỗi|trong\s+1|một)?\s*(?:\d+(?:[.,]\d+)?\s*)?"
    r"(?:viên(?:\s+\w+){0,3}|lọ|ống|gói|chai|tuýp|ml|g|mg|liều|giọt|nhát\s+xịt|miếng)[^:,;]{0,35}?(?:chứa|gồm)\s*:",
    flags=re.IGNORECASE,
)

SALT_PATTERN = re.compile(
    r"\b("
    r"hcl|hbr|hydroclorid|hydrochloride|hydrobromid|hydrobromide|maleat|maleate|"
    r"natri|sodium|kali|potassium|besilat|besylate|besilate|fumarat|fumarate|"
    r"tartrat|tartrate|sulfat|sulfate|phosphat|phosphate|mesylat|mesylate|"
    r"calcium|calci|citrat|citrate|succinat|succinate|acetat|acetate|"
    r"nitrat|nitrate|bromid|bromide|clorid|chloride|bicarbonat|bicarbonate|"
    r"trihydrat|trihydrate|dihydrat|dihydrate|monohydrat|monohydrate|hydrat|hydrate|"
    r"khan|anhydrous|micronized|hemihydrat|hemihydrate|sesquihydrat|sesquihydrate|pentahydrat|pentahydrate|"
    r"lactat|lactate|gluconat|gluconate|stearat|stearate|palmitat|palmitate|"
    r"valerat|valerate|propionat|propionate|dipropionat|dipropionate|"
    r"furoat|furoate|benzonat|benzoate|benzoat|tosylat|tosylate|ditosylat|ditosylate|"
    r"oxalat|oxalate|pamoate|pamoat|embonat|embonate|bitartrat|bitartrate|"
    r"disodium|monosodium|arginine|arginin|tert[\s-]*butylamin\w*|erbumin\w*|"
    r"axetil|proxetil|pivoxil|medoxomil|cilexetil|hyclate|olamine|tromethamin\w*|meglumin\w*|"
    r"diethylamin\w*|w/w|w/v|v/v|kl/kl|kl/tt|tt/tt|"
    r"dưới dạng.*|tương đương.*"
    r")\b",
    flags=re.IGNORECASE,
)

NOISE_TOKENS = {
    "ml", "mg", "g", "kg", "mcg", "ug", "µg", "iu", "ui", "l", "lít",
    "viên", "ống", "gói", "lọ", "chai", "tuýp", "miếng", "giọt", "nhát",
    "dd", "vừa đủ", "tá dược", "nước cất", "nước tinh khiết", "hỗn hợp",
    "mỗi", "chứa", "dạng", "w", "v", "tt", "kl", "loại", "hàm lượng",
}

DOSAGE_PATTERN = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mg|g|kg|mcg|ug|µg|ml|l|iu|ui|%|mmol|meq|triệu\s*đơn\s*vị|đv)\b"
    r"(?:\s*/\s*\d*(?:[.,]\d+)?\s*(?:ml|l|g|mg|viên|ống|gói|lọ))?",
    flags=re.IGNORECASE,
)

TRAILING_NUM_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\b")

BUILTIN_ALIAS_MAP = {
    "paracetamol": "Acetaminophen",
    "aspirin": "Acetylsalicylic acid",
    "acid acetylsalicylic": "Acetylsalicylic acid",
    "albuterol": "Salbutamol",
    "pseudoephrin": "Pseudoephedrine",
    "pseudoephedrin": "Pseudoephedrine",
    "chlorpheniramin": "Chlorpheniramine",
    "clorpheniramin": "Chlorpheniramine",
    "amoxicilin": "Amoxicillin",
    "acid clavulanic": "Clavulanic acid",
    "clavulanat": "Clavulanic acid",
    "diclofenac": "Diclofenac",
    "omeprazol": "Omeprazole",
    "esomeprazol": "Esomeprazole",
    "lansoprazol": "Lansoprazole",
    "pantoprazol": "Pantoprazole",
    "atorvastatin": "Atorvastatin",
    "simvastatin": "Simvastatin",
    "rosuvastatin": "Rosuvastatin",
    "amlodipin": "Amlodipine",
    "losartan": "Losartan",
    "metformin": "Metformin",
    "clopidogrel": "Clopidogrel",
    "cetirizin": "Cetirizine",
    "loratadin": "Loratadine",
    "fexofenadin": "Fexofenadine",
    "ciprofloxacin": "Ciprofloxacin",
    "levofloxacin": "Levofloxacin",
    "azithromycin": "Azithromycin",
    "cefuroxim": "Cefuroxime",
    "cefixim": "Cefixime",
    "cefpodoxim": "Cefpodoxime",
    "cephalexin": "Cefalexin",
    "cefalexin": "Cefalexin",
    "caffein": "Caffeine",
    "cafein": "Caffeine",
    "phenylephrin": "Phenylephrine",
    "dextromethorphan": "Dextromethorphan",
    "guaifenesin": "Guaifenesin",
    "diphenhydramin": "Diphenhydramine",
    "promethazin": "Promethazine",
    "prednisolon": "Prednisolone",
    "methylprednisolon": "Methylprednisolone",
    "dexamethason": "Dexamethasone",
    "meloxicam": "Meloxicam",
    "celecoxib": "Celecoxib",
    "piroxicam": "Piroxicam",
    "naproxen": "Naproxen",
    "warfarin": "Warfarin",
    "furosemid": "Furosemide",
    "spironolacton": "Spironolactone",
    "hydroclorothiazid": "Hydrochlorothiazide",
    "captopril": "Captopril",
    "enalapril": "Enalapril",
    "bisoprolol": "Bisoprolol",
    "atenolol": "Atenolol",
    "metoprolol": "Metoprolol",
    "nifedipin": "Nifedipine",
    "glimepirid": "Glimepiride",
    "glibenclamid": "Glyburide",
    "fluconazol": "Fluconazole",
    "itraconazol": "Itraconazole",
    "metronidazol": "Metronidazole",
    "albendazol": "Albendazole",
    "domperidon": "Domperidone",
    "loperamid": "Loperamide",
    "cloramphenicol": "Chloramphenicol",
    "acid ascorbic": "Ascorbic acid",
    "vitamin c": "Ascorbic acid",
    "vitamin b6": "Pyridoxine",
    "b6": "Pyridoxine",
    "pyridoxin": "Pyridoxine",
    "vitamin b12": "Cyanocobalamin",
    "b12": "Cyanocobalamin",
    "vitamin d3": "Cholecalciferol",
    "cholecalciferol": "Cholecalciferol",
    "acid folic": "Folic acid",
    "folic": "Folic acid",
    "pp": "Nicotinamide",
    "vitamin pp": "Nicotinamide",
    "nicotinamid": "Nicotinamide",
    "sắt": "Iron",
    "sắt fumarat": "Ferrous fumarate",
    "sắt sulfat": "Ferrous sulfate anhydrous",
    "sắt gluconat": "Ferrous gluconate",
    "methyl salicylat": "Methyl salicylate (topical)",
    "methyl salicylate": "Methyl salicylate (topical)",
    # Verified DDInter botanical aliases
    "bạch quả": "Ginkgo biloba",
    "ginkgo biloba": "Ginkgo biloba",
    "cam thảo": "Licorice",
    "licorice": "Licorice",
    "nhân sâm": "Ginseng",
    "ginseng": "Ginseng",
    "gừng": "Ginger",
    "ginger": "Ginger",
    "nghệ": "Turmeric",
    "turmeric": "Turmeric",
    "tỏi": "Garlic",
    "garlic": "Garlic",
    "cây kế sữa": "Milk thistle",
    "silymarin": "Milk thistle",
    "milk thistle": "Milk thistle",
    "nữ lang": "Valerian",
    "valerian": "Valerian",
    "lô hội": "Aloe Vera Leaf",
    "nha đam": "Aloe Vera Leaf",
    "aloe vera leaf": "Aloe Vera Leaf",
    "cúc la mã": "Chamomile",
    "chamomile": "Chamomile",
    "đinh hương": "Clove",
    "clove": "Clove",
    "mã đề": "Plantago seed",
    "plantago seed": "Plantago seed",
    "cà độc dược": "Belladonna",
    "belladonna": "Belladonna",
    "cọ lùn": "Saw palmetto",
    "saw palmetto": "Saw palmetto",
    "cúc tím": "Echinacea",
    "echinacea": "Echinacea",
    "st. john's wort": "St. John's Wort",
}


def norm_text(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFC", str(s))
    return re.sub(r"\s+", " ", s.strip().lower())


def download_dav() -> int:
    RAW_DAV_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing_count = 0
    if RAW_DAV_PATH.exists():
        with open(RAW_DAV_PATH, "r", encoding="utf-8") as f:
            for _ in f:
                existing_count += 1

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})

    def fetch_page(skip: int, limit: int = 1000) -> dict:
        payload = {"SoDangKyThuoc": {}, "KichHoat": True, "skipCount": skip, "maxResultCount": limit}
        for attempt in range(3):
            try:
                r = session.post(DAV_URL, json=payload, timeout=30)
                r.raise_for_status()
                j = r.json()
                if j.get("success") and isinstance(j.get("result"), dict):
                    return j["result"]
                raise RuntimeError(f"Unexpected DAV response: {str(j)[:200]}")
            except Exception as e:
                if attempt == 2:
                    raise
                time.sleep(2 ** (attempt + 1))
        return {}

    first = fetch_page(0, 1)
    total_count = int(first.get("totalCount") or 0)
    print(f"[DAV] totalCount={total_count}, existing_lines={existing_count}")

    if existing_count >= total_count and total_count > 0:
        print("[DAV] Already downloaded completely, skipping download.")
        return existing_count

    mode = "a" if existing_count > 0 else "w"
    skip = existing_count
    batch_size = 1000

    with open(RAW_DAV_PATH, mode, encoding="utf-8") as f:
        while skip < total_count:
            res = fetch_page(skip, batch_size)
            items = res.get("items") or []
            if not items:
                break
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
            f.flush()
            skip += len(items)
            if skip % 10000 == 0 or skip >= total_count:
                print(f"[DAV] Progress: {skip}/{total_count}")
            time.sleep(0.3)

    return skip


def build_ddinter() -> tuple[dict[str, tuple[str, str]], int]:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(RAW_DDINTER_GLOB))
    if not files:
        raise FileNotFoundError(f"No DDInter CSVs found at {RAW_DDINTER_GLOB}")

    dfs = [pd.read_csv(f) for f in files]
    df = pd.concat(dfs, ignore_index=True)

    # Canonicalize undirected pairs
    a_gt_b = df["Drug_A"].astype(str) > df["Drug_B"].astype(str)
    id_a = df["DDInterID_A"].where(~a_gt_b, df["DDInterID_B"])
    drug_a = df["Drug_A"].where(~a_gt_b, df["Drug_B"])
    id_b = df["DDInterID_B"].where(~a_gt_b, df["DDInterID_A"])
    drug_b = df["Drug_B"].where(~a_gt_b, df["Drug_A"])

    pairs_df = pd.DataFrame({
        "ddinter_id_a": id_a,
        "drug_a": drug_a,
        "ddinter_id_b": id_b,
        "drug_b": drug_b,
        "level": df["Level"],
    }).drop_duplicates(subset=["drug_a", "drug_b"]).reset_index(drop=True)

    pairs_path = CLEAN_DIR / "ddinter_pairs.csv"
    pairs_df.to_csv(pairs_path, index=False, encoding="utf-8")

    # Unique drugs
    drugs_a = pairs_df[["ddinter_id_a", "drug_a"]].rename(columns={"ddinter_id_a": "ddinter_id", "drug_a": "drug_name"})
    drugs_b = pairs_df[["ddinter_id_b", "drug_b"]].rename(columns={"ddinter_id_b": "ddinter_id", "drug_b": "drug_name"})
    drugs_df = pd.concat([drugs_a, drugs_b], ignore_index=True).drop_duplicates(subset=["drug_name"]).sort_values("drug_name").reset_index(drop=True)
    drugs_df["drug_name_norm"] = drugs_df["drug_name"].apply(norm_text)

    drugs_path = CLEAN_DIR / "ddinter_drugs.csv"
    drugs_df.to_csv(drugs_path, index=False, encoding="utf-8")

    # Build lookup: norm_name -> (exact_drug_name, ddinter_id)
    # Prefer exact base name without parentheses if both exist
    dd_lookup: dict[str, tuple[str, str]] = {}
    for _, row in drugs_df.iterrows():
        n = row["drug_name_norm"]
        if n not in dd_lookup:
            dd_lookup[n] = (row["drug_name"], row["ddinter_id"])

    print(f"[DDInter] Dedup pairs={len(pairs_df)}, unique drugs={len(drugs_df)}")
    return dd_lookup, len(pairs_df)


def resolve_token_to_ddinter(
    ing: str, dd_lookup: dict[str, tuple[str, str]]
) -> tuple[str, str, str] | None:
    """Resolve a normalized VN ingredient token to (dd_name, dd_id, method) or None."""
    if not ing:
        return None
    if ing in BUILTIN_ALIAS_MAP:
        t_norm = norm_text(BUILTIN_ALIAS_MAP[ing])
        if t_norm in dd_lookup:
            return dd_lookup[t_norm][0], dd_lookup[t_norm][1], "builtin_dict"
    if ing in dd_lookup:
        return dd_lookup[ing][0], dd_lookup[ing][1], "exact"
    if (ing + "e") in dd_lookup:
        return dd_lookup[ing + "e"][0], dd_lookup[ing + "e"][1], "suffix_e"
    if ing.startswith("acid "):
        swapped = ing[5:].strip() + " acid"
        if swapped in dd_lookup:
            return dd_lookup[swapped][0], dd_lookup[swapped][1], "acid_swap"
    if "clor" in ing:
        cl_fixed = ing.replace("clor", "chlor")
        for cand in (cl_fixed, cl_fixed + "e"):
            if cand in dd_lookup:
                return dd_lookup[cand][0], dd_lookup[cand][1], "vn_clor_chlor"
        if cl_fixed.startswith("acid "):
            swapped = cl_fixed[5:].strip() + " acid"
            if swapped in dd_lookup:
                return dd_lookup[swapped][0], dd_lookup[swapped][1], "vn_clor_acid"
    return None


def is_herbal_text(hoat_chat_norm: str) -> bool:
    if not hoat_chat_norm:
        return False
    if any(kw in hoat_chat_norm for kw in HERBAL_EXTRACT_KEYWORDS):
        return True
    if HERBAL_WORD_PATTERN.search(hoat_chat_norm):
        return True
    return False


def extract_ddinter_botanicals(raw: str) -> list[str]:
    if not raw:
        return []
    text = norm_text(raw)
    text = re.sub(r"\bcông\s+nghệ\b", " ", text)
    found: list[str] = []
    seen: set[str] = set()
    for pat, dd_norm in DDINTER_BOTANICAL_PATTERNS:
        if pat.search(text) and dd_norm not in seen:
            seen.add(dd_norm)
            found.append(dd_norm)
    return found


def split_ingredients(raw: str) -> list[str]:
    if not raw:
        return []
    cleaned = CONTAINER_PREFIX_PATTERN.sub(" ", raw)
    # Remove parenthetical notes like (dưới dạng ...) or (tương đương ...)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    parts = re.split(r"[,;+/\n]", cleaned)
    result = []
    for p in parts:
        p = DOSAGE_PATTERN.sub(" ", p)
        p = SALT_PATTERN.sub(" ", p)
        p = TRAILING_NUM_PATTERN.sub(" ", p)
        p = re.sub(r"[:\-–•()]+", " ", p)
        p = norm_text(p)
        if not p or len(p) < 2 or p in NOISE_TOKENS:
            continue
        result.append(p)
    # Deduplicate preserving order
    seen = set()
    uniq = []
    for x in result:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def build_vn_drugs_and_aliases(dd_lookup: dict[str, tuple[str, str]]) -> tuple[int, int]:
    vn_rows = []
    all_vn_ingredients = set()

    with open(RAW_DAV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            ten_thuoc = (item.get("tenThuoc") or "").strip()
            if not ten_thuoc:
                continue
            info = item.get("thongTinThuocCoBan") or {}
            hoat_chat = (info.get("hoatChatChinh") or "").strip()
            hoat_chat_norm = norm_text(hoat_chat)

            is_herbal = is_herbal_text(hoat_chat_norm)
            if not hoat_chat:
                ingredients: list[str] = []
            else:
                parsed = split_ingredients(hoat_chat)
                botanicals = extract_ddinter_botanicals(hoat_chat)
                if is_herbal:
                    # Keep DDInter-resolvable active compounds + verified DDInter botanicals
                    kept = [tok for tok in parsed if resolve_token_to_ddinter(tok, dd_lookup) is not None]
                    ingredients = list(dict.fromkeys(kept + botanicals))
                else:
                    ingredients = list(dict.fromkeys(parsed + botanicals))
                for ing in ingredients:
                    all_vn_ingredients.add(ing)

            vn_rows.append({
                "so_dang_ky": (item.get("soDangKy") or "").strip(),
                "ten_thuoc": ten_thuoc,
                "ten_thuoc_norm": norm_text(ten_thuoc),
                "is_het_han": bool(item.get("isHetHan")),
                "hoat_chat_raw": hoat_chat,
                "ham_luong": (info.get("hamLuong") or "").strip(),
                "dang_bao_che": (info.get("dangBaoChe") or "").strip(),
                "is_herbal": is_herbal,
                "ingredients_clean": json.dumps(ingredients, ensure_ascii=False),
            })

    vn_df = pd.DataFrame(vn_rows)
    vn_path = CLEAN_DIR / "vn_drugs.csv"
    vn_df.to_csv(vn_path, index=False, encoding="utf-8")

    # Build ingredient_alias.csv
    alias_rows = []
    mapped_vn = set()

    def add_alias(vn_norm: str, dd_name: str, dd_id: str, method: str):
        if vn_norm not in mapped_vn:
            mapped_vn.add(vn_norm)
            alias_rows.append({
                "vn_name_norm": vn_norm,
                "ddinter_drug_name": dd_name,
                "ddinter_id": dd_id,
                "match_method": method,
            })

    # 1. Built-in dictionary (always include even if not in VN sample, e.g. aspirin)
    for vn_k, dd_target in BUILTIN_ALIAS_MAP.items():
        t_norm = norm_text(dd_target)
        if t_norm in dd_lookup:
            dd_name, dd_id = dd_lookup[t_norm]
            add_alias(vn_k, dd_name, dd_id, "builtin_dict")

    # 2. Match remaining VN ingredients
    for ing in sorted(all_vn_ingredients):
        if ing in mapped_vn:
            continue
        hit = resolve_token_to_ddinter(ing, dd_lookup)
        if hit:
            add_alias(ing, hit[0], hit[1], hit[2])

    alias_df = pd.DataFrame(alias_rows).sort_values("vn_name_norm").reset_index(drop=True)
    alias_path = CLEAN_DIR / "ingredient_alias.csv"
    alias_df.to_csv(alias_path, index=False, encoding="utf-8")

    print(f"[VN Drugs] Saved {len(vn_df)} rows ({vn_df['is_herbal'].sum()} herbal)")
    print(f"[Aliases] Saved {len(alias_df)} mapped aliases from {len(all_vn_ingredients)} unique VN ingredients")
    return len(vn_df), len(alias_df)


def load_existing_ddinter_lookup() -> dict[str, tuple[str, str]]:
    drugs_path = CLEAN_DIR / "ddinter_drugs.csv"
    drugs_df = pd.read_csv(drugs_path)
    dd_lookup: dict[str, tuple[str, str]] = {}
    for _, row in drugs_df.iterrows():
        n = norm_text(row["drug_name_norm"])
        if n and n not in dd_lookup:
            dd_lookup[n] = (str(row["drug_name"]).strip(), str(row["ddinter_id"]).strip())
    return dd_lookup


def main():
    import sys

    offline = "--offline" in sys.argv
    if offline and RAW_DAV_PATH.exists():
        print(f"[DAV] Offline mode: using existing {RAW_DAV_PATH}")
        dd_lookup = load_existing_ddinter_lookup()
    else:
        download_dav()
        dd_lookup, _ = build_ddinter()
    build_vn_drugs_and_aliases(dd_lookup)


if __name__ == "__main__":
    main()
