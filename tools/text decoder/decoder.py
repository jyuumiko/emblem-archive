from pathlib import Path
from collections import defaultdict, Counter
import hashlib
import zipfile
import json
import csv
import io
import traceback

from PIL import Image, ImageDraw

# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parent

import tempfile
import atexit
import zipfile

ZIP_PATH = ROOT / "messages.zip"

if not ZIP_PATH.is_file():

    messages_directory = ROOT / "Messages"

    if not messages_directory.is_dir():

        raise SystemExit(
            "No message data found. Place messages.zip "
            "or the extracted Messages folder beside decoder.py."
        )

    # Provide the original ZIP-based decoder with an
    # equivalent temporary archive.
    #
    # Original payload and font bytes are unchanged.

    temporary_archive = tempfile.TemporaryDirectory()

    atexit.register(
        temporary_archive.cleanup
    )

    ZIP_PATH = (
        Path(temporary_archive.name)
        / "messages.zip"
    )

    with zipfile.ZipFile(
        ZIP_PATH,
        "w",
        compression=zipfile.ZIP_STORED
    ) as archive:

        for path in messages_directory.rglob("*"):

            if path.is_file():

                archive.write(
                    path,
                    path.relative_to(ROOT).as_posix()
                )

        # Preserve root-level JSON metadata extracted
        # from the original message archive, if supplied.

        for path in ROOT.glob("*.json"):

            if path.name.lower() not in (
                "glyphs.json",
                "mapping.json"
            ):

                archive.write(
                    path,
                    path.name
                )
MAPPING_PATH = ROOT / "mapping.json"

ORIGINAL_OUT = ROOT / "output"

import shutil

OUT = ROOT / "output"

OUT.mkdir(
    parents=True,
    exist_ok=True
)

# Keep the supplied dictionary unchanged.
# Seed the decoder's working dictionary from it.

original_dictionary = ROOT / "glyphs.json"

if not original_dictionary.is_file():

    raise SystemExit(
        "glyphs.json is missing."
    )

shutil.copyfile(
    original_dictionary,
    OUT / "glyphs.json"
)

OUT.mkdir(parents=True, exist_ok=True)

FONT_WIDTH = 256
FONT_HEIGHT = 384

GLYPH_WIDTH = 16
GLYPH_HEIGHT = 16

FONT_BYTES = 49152

BANK_OFFSETS = {
    0x40: 0,
    0x41: 256
}


# ==================================================
#A UDITED ESMD CONTROL COMMANDS
# ==================================================

ESMD_PARAMETER_LENGTHS = {
    0x50: 2,
    0x51: 2,
    0x53: 1,
    0x54: 0,
    0x56: 1,
    0x57: 1,
    0x58: 1,
    0x59: 2,
    0x5A: 2,
    0x5C: 1,
    0x5D: 1,
}

ESMD_CONTROL_COUNTS = {}
ESMD_CONTROL_MISMATCHES = {}
ESMD_CONSUMED_PARAMETER_BYTES = 0

# These are experimentally supported command
# definitions, not a complete ESMD specification.

INDEX_SHIFTS = [-1, 0, 1]

SELECTED_SHIFT = 0

USE_PROVISIONAL_GLOBAL_MAPPING = False

GENERATE_UNKNOWN_GLYPH_PAGES = False

PAGE_SIZE = 144

ERRORS = []
IMAGE_ERRORS = []

# ==================================================
# INPUT VALIDATION
# ==================================================

if not ZIP_PATH.exists():

    raise FileNotFoundError(
        f"Cannot find {ZIP_PATH}"
    )

if MAPPING_PATH.exists():

    GLOBAL_MAPPING = json.loads(
        MAPPING_PATH.read_text(
            encoding="utf-8-sig"
        )
    )

else:

    GLOBAL_MAPPING = {}

# ==================================================
# HISTORICAL SEARCH TERMINOLOGY
# ==================================================

TARGETS = {
    "Archanea": {
        "マルス": "Marth / Mars",
        "チェイニー": "Xane",
        "ジェイク": "Jake",
        "アンナ": "Anna",
        "ナーガ": "Naga",
        "チキ": "Tiki",
        "ガトー": "Gotoh",
        "バヌトゥ": "Bantu",
        "メディウス": "Medeus",
        "ガーネフ": "Gharnef",
        "アカネイア": "Archanea",
        "マムクート": "Manakete",
        "ファルシオン": "Falchion",
        "スターライト": "Starlight",
        "アリティア": "Altea",
        "アンリ": "Anri",
        "アルテミス": "Artemis",
        "カミュ": "Camus",
        "シリウス": "Sirius",
        "ミネルバ": "Minerva",
        "ミシェイル": "Michalis",
        "封印の盾": "Shield of Seals",
        "星のオーブ": "Starsphere",
        "光のオーブ": "Lightsphere",
        "大地のオーブ": "Geosphere",
        "命のオーブ": "Lifesphere",
        "闇のオーブ": "Darksphere"
    },

    "Gaiden": {
        "アルム": "Alm",
        "セリカ": "Celica",
        "ソフィア": "Zofia",
        "リゲル": "Rigel",
        "ドーマ": "Duma",
        "ミラ": "Mila",
        "バレンシア": "Valentia",
        "ジーク": "Zeke",
        "魔戦士": "Dread Fighter",
    },

    "Jugdral": {
        "レヴィン": "Lewyn",
        "レビン": "Lewyn variant",
        "フォルセティ": "Forseti",
        "セティ": "Ced",
        "シレジア": "Silesse",
        "ユグドラル": "Jugdral",
        "ユグディ": "Jugudi",
        "ユグド": "Jugd",
        "シグルド": "Sigurd",
        "セリス": "Seliph",
        "アルヴィス": "Arvis",
        "ディアドラ": "Deirdre",
        "ユリウス": "Julius",
        "ジュリアス": "Julius variant",
        "ロプトウス": "Loptyr",
        "ティルフィング": "Tyrfing",
        "バルムンク": "Balmung",
        "ミストルティン": "Mystletainn",
        "ゲイボルグ": "Gae Bolg",
        "グングニル": "Gungnir",
        "イチイバル": "Yewfelle",
        "ファラフレイム": "Valflame",
        "トールハンマー": "Mjolnir",
        "ガレ": "Galle",
        "十二聖戦士": "Twelve Crusaders",
        "聖戦士": "Holy Crusader",
        "聖痕": "Holy Mark",
        "吟遊詩人": "Wandering bard",
        "ナーガの書": "Book of Naga"
    },

    "Thracia": {
        "トラキア": "Thracia",
        "リーフ": "Leif",
        "フィン": "Finn",
        "ナンナ": "Nanna",
        "マンスター": "Munster",
        "疲労": "Fatigue",
        "捕獲": "Capture",
        "聖戦士の書": "Crusader Scroll"
    },

    "FE64": {
        "アイク": "Early Roy / Ike",
        "ロイ": "Roy",
        "エフラム": "Ephraim",
        "エリウッド": "Eliwood",
        "カレル": "Karel",
        "イドゥン": "Idunn",
        "タキ": "Taki",
        "ヘレン": "Helen",
        "リネット": "Lynette",
        "ボールズ": "Early Bors",
        "レイ": "Rei",
        "アロン": "Aron",
        "オワイン": "Owain",
        "暗黒の巫女": "Maiden of Darkness",
        "ファイアーエムブレム": "Fire Emblem",
        "炎の紋章": "Fire Emblem",
        "ほのおのもんしょう": "Fire Emblem"
    },

    "Binding_Blazing_Blade": {
        "エレブ": "Elibe",
        "リキア": "Lycia",
        "ベルン": "Bern",
        "ニニアン": "Ninian",
        "ニルス": "Nils",
        "ネルガル": "Nergal",
        "ゼフィール": "Zephiel",
        "リリーナ": "Lilina",
        "ヘクトル": "Hector",
        "リン": "Lyn",
        "ロイド": "Lloyd",
        "レベッカ": "Rebecca",
        "リベカ": "Rebecca variant",
        "アトス": "Athos",
        "ブラミモンド": "Bramimond",
        "デュランダル": "Durandal",
        "アルマーズ": "Armads",
        "フォルブレイズ": "Forblaze",
        "アーリアル": "Aureola",
        "アポカリプス": "Apocalypse",
        "エッケザックス": "Eckesachs",
        "マルテ": "Maltet",
        "ミュルグレ": "Murgleis",
        "封印の剣": "Binding Blade",
        "烈火の剣": "Blazing Blade",
        "人竜戦役": "Scouring",
        "八神将": "Eight Legends",
        "竜の門": "Dragon Gate",
        "神将器": "Divine Weapons"
    },

    "Sacred_Stones": {
        "マギヴァル": "Magvel",
        "エイリーク": "Eirika",
        "エフラム": "Ephraim",
        "ヨシュア": "Joshua",
        "カイル": "Kyle",
        "リオン": "Lyon",
        "ミルラ": "Myrrh",
        "グラド": "Grado",
        "ルネス": "Renais",
        "フレリア": "Frelia",
        "ラーチェル": "L'Arachel",
        "サレフ": "Saleh",
        "ゼト": "Seth",
        "フォデス": "Fomortiis",
        "魔王": "Demon King",
        "聖石": "Sacred Stone",
        "ジークリンデ": "Sieglinde",
        "ジークムント": "Siegmund",
        "ガルム": "Garm",
        "グレイプニル": "Gleipnir",
        "イーヴァルディ": "Ivaldi",
        "エクスカリバー": "Excalibur",
        "ガーゴイル": "Gargoyle",
        "ドラゴンゾンビ": "Draco Zombie",
        "バール": "Bael",
        "スケルトン": "Skeleton",
        "ゾンビ": "Zombie",
        "ゴーレム": "Golem",
        "召喚": "Summoning",
        "しょうかん": "Summoning"
    },

    "Tellius": {
        "テリウス": "Tellius",
        "アイク": "Ike",
        "パリス": "Paris",
        "セネリオ": "Soren",
        "ミカヤ": "Micaiah",
        "サザ": "Sothe",
        "ゼルギウス": "Zelgius",
        "アシュナード": "Ashnard",
        "セフェラン": "Sephiran",
        "エリンシア": "Elincia",
        "クルトナーガ": "Kurthnaga",
        "ナーシル": "Nasir",
        "ラジャイオン": "Rajaion",
        "デギンハンザー": "Deghinsea",
        "アスタルテ": "Ashera",
        "ユンヌ": "Yune",
        "アスタテューヌ": "Ashunera",
        "ラグズ": "Laguz",
        "ベオク": "Beorc",
        "ゴルドア": "Goldoa",
        "デイン": "Daein",
        "クリミア": "Crimea",
        "ガリア": "Gallia",
        "漆黒の騎士": "Black Knight",
        "ブラックナイト": "Black Knight class",
        "ラグネル": "Ragnell",
        "エタルド": "Alondite",
        "ウルヴァン": "Urvan",
        "化身": "Transformation",
        "化身ゲージ": "Transformation Gauge",
        "女神の加護": "Goddess Protection",
        "奥義": "Mastery Skill",
        "竜鱗": "Dragon Scales"
    },

    "Emblem_Saga": {
        "ミラドナ": "Miradona",
        "ミラドーナ": "Miradona variant",
        "ナーガドラゴン": "Naga Dragon",
        "ガーゼル": "Gerxel",
        "ユトナ": "Yutona",
        "ナルサス": "Narcus",
        "エムブレム": "Emblem",
        "エンブレム": "Emblem variant",
        "フォーセリア": "Forceria",
        "フォルセリア": "Forceria variant",
        "エミユ": "Emiyu",
        "カナン": "Canaan",
        "リーヴェ": "Reeve",
        "サリア": "Salia",
        "レダ": "Leda",
        "ワーナー": "Warner",
        "ファリス": "Faris",
        "レイテル": "Reitel",
        "リシュエル": "Rishel",
        "ダニエル": "Daniel",
        "アルベルト": "Albert",
        "テオ": "Teo",
        "ヤコブ": "Jacob",
        "レスフィーヌ": "Lesfeen",
        "マルス神殿": "Mars Temple",
        "マルスの港": "Port Mars",
        "エーゼンバッハ": "Eisenbach",
        "未使用": "Unused",
        "みしよう": "Unused"
    },


    "Historical_Mechanics": {
        "変身": "Transformation",
        "へんしん": "Transformation",
        "ものまね": "Mimicry",
        "友情": "Friendship",
        "恋愛": "Romance",
        "支援": "Support",
        "結婚": "Marriage",
        "好感度": "Affection",
        "疲労": "Fatigue",
        "持久力": "Endurance",
        "たいりょく": "Endurance",
        "収入": "Income",
        "維持費": "Maintenance Cost",
        "資金": "Funds",
        "コスト": "Cost",
        "属性": "Attribute",
        "耐性": "Resistance",
        "成長率": "Growth Rate",
        "成長曲線": "Growth Curve",
        "経験値": "Experience",
        "指揮官": "Commander",
        "軍団": "Army",
        "部隊": "Unit group",
        "背後": "Rear Attack",
        "神竜": "Divine Dragon",
        "神竜王": "Divine Dragon King",
        "地竜": "Earth Dragon",
        "暗黒竜": "Dark Dragon",
        "竜石": "Dragonstone",
        "竜族": "Dragon Tribe",
        "聖竜": "Holy Dragon",
        "母なる竜": "Mother Dragon",
        "古代文明": "Ancient Civilisation",
        "封印": "Seal",
        "伝説": "Legend",
        "古代": "Ancient",
        "神話": "Mythology",
        "聖剣": "Holy Sword",
        "神剣": "Divine Sword",
        "聖武器": "Holy Weapon",
        "転生": "Reincarnation",
        "復活": "Resurrection",
        "不死": "Immortality",
        "異大陸": "Another continent"
    }
}

# ==================================================
# GENERAL HELPERS
# ==================================================

def write_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


def write_csv(path, rows, fields):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fields,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(rows)


def sha256(data):

    return hashlib.sha256(data).hexdigest()


# ==================================================
# SAFE IMAGE SAVING
# ==================================================

def safe_save_image(image, destination):

    destination = Path(destination)

    try:

        destination.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        image.save(
            destination,
            format="PNG"
        )

        return True

    except Exception as error:

        print(
            f"WARNING: Failed to save "
            f"{destination.name}"
        )

        print(f"Reason: {error}")

        first_error = str(error)

    # Alternative save through an in-memory buffer.

    try:

        buffer = io.BytesIO()

        image.save(
            buffer,
            format="PNG"
        )

        destination.write_bytes(
            buffer.getvalue()
        )

        print(
            f"Alternative save succeeded: "
            f"{destination.name}"
        )

        return True

    except Exception as fallback_error:

        print(
            f"Alternative save failed: "
            f"{destination.name}"
        )

        second_error = str(fallback_error)

    # Try a shorter output path.

    try:

        fallback_folder = (
            OUT / "Glyph_Images_Fallback"
        )

        fallback_folder.mkdir(
            parents=True,
            exist_ok=True
        )

        unique_prefix = sha256(
            str(destination).encode("utf-8")
        )[:10]

        fallback_path = (
            fallback_folder
            / (
                unique_prefix
                + "_"
                + destination.name
            )
        )

        buffer = io.BytesIO()

        image.save(
            buffer,
            format="PNG"
        )

        fallback_path.write_bytes(
            buffer.getvalue()
        )

        print(
            f"Saved to alternate directory: "
            f"{fallback_path}"
        )

        IMAGE_ERRORS.append({
            "original_destination":
                str(destination),
            "fallback_destination":
                str(fallback_path),
            "first_error":
                first_error,
            "second_error":
                second_error,
            "status":
                "Saved at alternate location"
        })

        return True

    except Exception as final_error:

        IMAGE_ERRORS.append({
            "destination":
                str(destination),
            "first_error":
                first_error,
            "second_error":
                second_error,
            "final_error":
                str(final_error),
            "status":
                "Image skipped"
        })

        print(
            f"Skipping image: "
            f"{destination.name}"
        )

        print(
            "Research processing will continue."
        )

        return False


# ==================================================
# LOAD MESSAGE RESOURCES DIRECTLY FROM ZIP
# ==================================================

RESOURCES = {}

with zipfile.ZipFile(ZIP_PATH, "r") as archive:

    for name in archive.namelist():

        normalized = name.replace("\\", "/")

        parts = normalized.split("/")

        if not parts:
            continue

        filename = parts[-1]

        if filename not in {
            "Payload.bin",
            "Font.bin"
        }:
            continue

        if len(parts) < 2:
            continue

        resource_id = parts[-2]

        RESOURCES.setdefault(
            resource_id,
            {}
        )

        RESOURCES[resource_id][filename] = (
            archive.read(name)
        )

RESOURCES = {
    resource_id: data
    for resource_id, data in RESOURCES.items()
    if "Payload.bin" in data
    and "Font.bin" in data
}

if not RESOURCES:

    raise RuntimeError(
        "No paired Payload.bin and Font.bin "
        "resources were found in the ZIP."
    )

print(
    f"Loaded {len(RESOURCES)} unique "
    f"message resources."
)

# ==================================================
# ASSOCIATE HASHES WITH GAME FILENAMES
# ==================================================

RESOURCE_NAMES = defaultdict(list)

inventory_candidates = [
    ROOT / "Message_Inventory.csv",

    ROOT
    / "Fire_Emblem_Investigation"
    / "Comprehensive_Recovery"
    / "Message_Inventory.csv"
]

for inventory in inventory_candidates:

    if not inventory.exists():
        continue

    with inventory.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:

        for row in csv.DictReader(f):

            build = row.get("build", "")

            if build not in {
                "Dengeki",
                "Prelude"
            }:
                continue

            checksum = row.get("sha256", "")

            RESOURCE_NAMES[checksum].append({
                "build": build,
                "resource":
                    row.get("resource", "")
            })

    break


def resource_label(resource_id):

    names = RESOURCE_NAMES.get(
        resource_id,
        []
    )

    if not names:
        return resource_id

    return " | ".join(
        f"{item['build']}:"
        f"{item['resource']}"
        for item in names
    )


# ==================================================
# FONT RENDERING
# ==================================================

def render_font(font):

    if len(font) < FONT_BYTES:

        raise ValueError(
            f"Font too short: "
            f"{len(font)} bytes"
        )

    pixels = bytearray()

    for value in font[:FONT_BYTES]:

        pixels.append(
            (value & 15) * 17
        )

        pixels.append(
            (value >> 4) * 17
        )

    return Image.frombytes(
        "L",
        (FONT_WIDTH, FONT_HEIGHT),
        bytes(pixels)
    )


def split_glyphs(atlas):

    glyphs = []

    columns = (
        FONT_WIDTH // GLYPH_WIDTH
    )

    rows = (
        FONT_HEIGHT // GLYPH_HEIGHT
    )

    for row in range(rows):

        for col in range(columns):

            x = col * GLYPH_WIDTH
            y = row * GLYPH_HEIGHT

            glyph = atlas.crop((
                x,
                y,
                x + GLYPH_WIDTH,
                y + GLYPH_HEIGHT
            ))

            glyphs.append(glyph)

    return glyphs


# ==================================================
# IDENTIFY EXACT AND APPROXIMATE GLYPHS
# ==================================================

def glyph_identity(glyph):

    raw = glyph.tobytes()

    if len(set(raw)) <= 1:
        return None, None

    exact_hash = sha256(raw)

    binary = bytes(
        1 if value >= 128 else 0
        for value in raw
    )

    shape_hash = sha256(binary)

    return exact_hash, shape_hash


GLYPH_IMAGES = {}

EXACT_GROUPS = defaultdict(list)

SHAPE_GROUPS = defaultdict(list)

RESOURCE_GLYPHS = {}

for number, (resource_id, data) in enumerate(
    RESOURCES.items(),
    1
):

    try:

        atlas = render_font(
            data["Font.bin"]
        )

        glyphs = split_glyphs(atlas)

        RESOURCE_GLYPHS[
            resource_id
        ] = []

        for index, glyph in enumerate(glyphs):

            exact, shape = glyph_identity(
                glyph
            )

            RESOURCE_GLYPHS[
                resource_id
            ].append(exact)

            if exact is None:
                continue

            GLYPH_IMAGES.setdefault(
                exact,
                glyph
            )

            EXACT_GROUPS[exact].append({
                "resource_id":
                    resource_id,
                "index":
                    index
            })

            SHAPE_GROUPS[shape].append({
                "exact_hash":
                    exact,
                "resource_id":
                    resource_id,
                "index":
                    index
            })

        if (
            number % 20 == 0
            or number == len(RESOURCES)
        ):

            print(
                f"Processed fonts: "
                f"{number}/{len(RESOURCES)}"
            )

    except Exception as error:

        ERRORS.append({
            "resource": resource_id,
            "error": str(error)
        })

# Preserve the same ID generation method as
# the original script so existing dictionary
# entries remain compatible with the same ZIP.

GLYPH_IDS = {}

for number, checksum in enumerate(
    sorted(EXACT_GROUPS),
    1
):

    GLYPH_IDS[checksum] = (
        f"G{number:05d}"
    )

ID_TO_HASH = {
    glyph_id: checksum
    for checksum, glyph_id
    in GLYPH_IDS.items()
}

print(
    f"Unique glyphs: {len(EXACT_GROUPS)}"
)

# ==================================================
# PERSISTENT MANUAL DICTIONARY
# ==================================================

ORIGINAL_DICTIONARY_PATH = (
    ORIGINAL_OUT / "glyphs.json"
)

DICTIONARY_PATH = (
    OUT / "glyphs.json"
)

if not ORIGINAL_DICTIONARY_PATH.exists():
    raise FileNotFoundError(
        ORIGINAL_DICTIONARY_PATH
    )

if not DICTIONARY_PATH.exists():
    DICTIONARY_PATH.write_bytes(
        ORIGINAL_DICTIONARY_PATH.read_bytes()
    )

print(
    "Preserved original verified dictionary:",
    ORIGINAL_DICTIONARY_PATH
)

if DICTIONARY_PATH.exists():

    VERIFIED = json.loads(
        DICTIONARY_PATH.read_text(
            encoding="utf-8-sig"
        )
    )

else:

    VERIFIED = {}

    write_json(
        DICTIONARY_PATH,
        VERIFIED
    )

KNOWN = {}

for identifier, character in VERIFIED.items():

    checksum = ID_TO_HASH.get(
        identifier,
        identifier
    )

    if checksum not in EXACT_GROUPS:
        continue

    if not isinstance(character, str):
        continue

    if not character:
        continue

    KNOWN[checksum] = character

print(
    f"Loaded manual glyph labels: "
    f"{len(KNOWN)}"
)

# Export hash-based dictionary as well.
# Hashes remain consistent even if other
# glyphs are added to the dataset.

write_json(
    OUT / "glyph_hashes.json",
    KNOWN
)

# ==================================================
# BYTE-TO-GLYPH LOOKUP
# ==================================================

def lookup_glyph(
    resource_id,
    bank,
    code,
    shift=SELECTED_SHIFT
):

    if bank not in BANK_OFFSETS:
        return None

    index = (
        BANK_OFFSETS[bank]
        + code
        + shift
    )

    glyphs = RESOURCE_GLYPHS.get(
        resource_id,
        []
    )

    if not 0 <= index < len(glyphs):
        return None

    return glyphs[index]


# ==================================================
# GLYPH POSITION REPORT
# ==================================================

POSITION_ROWS = []

for checksum, occurrences in EXACT_GROUPS.items():

    positions = Counter(
        occurrence["index"]
        for occurrence in occurrences
    )

    sources = {
        occurrence["resource_id"]
        for occurrence in occurrences
    }

    POSITION_ROWS.append({
        "glyph_id":
            GLYPH_IDS[checksum],

        "sha256":
            checksum,

        "verified_character":
            KNOWN.get(checksum, ""),

        "occurrences":
            len(occurrences),

        "resources":
            len(sources),

        "different_positions":
            len(positions),

        "positions":
            " ".join(
                f"{index:03X}:{count}"
                for index, count
                in sorted(positions.items())
            )
    })

POSITION_ROWS.sort(
    key=lambda row: row["occurrences"],
    reverse=True
)

write_csv(
    OUT / "glyph_positions.csv",
    POSITION_ROWS,
    [
        "glyph_id",
        "sha256",
        "verified_character",
        "occurrences",
        "resources",
        "different_positions",
        "positions"
    ]
)

# ==================================================
# SHAPE MATCH REPORT
# ==================================================

SHAPE_ROWS = []

for shape_hash, occurrences in SHAPE_GROUPS.items():

    unique = sorted({
        entry["exact_hash"]
        for entry in occurrences
    })

    if len(unique) < 2:
        continue

    SHAPE_ROWS.append({
        "shape_hash":
            shape_hash,

        "matching_glyph_ids":
            " ".join(
                GLYPH_IDS[checksum]
                for checksum in unique
            ),

        "different_exact_glyphs":
            len(unique),

        "occurrences":
            len(occurrences)
    })

write_csv(
    OUT / "Shape_Match_Candidates.csv",
    SHAPE_ROWS,
    [
        "shape_hash",
        "matching_glyph_ids",
        "different_exact_glyphs",
        "occurrences"
    ]
)

# ==================================================
# OPTIONAL PROVISIONAL LABELS
# ==================================================

LEWYN_PATTERN = bytes.fromhex(
    "7a a1 9d 7e"
)

PROVISIONAL_SETS = defaultdict(set)

if USE_PROVISIONAL_GLOBAL_MAPPING:

    for resource_id, data in RESOURCES.items():

        if (
            data["Payload.bin"][0x25:0x29]
            != LEWYN_PATTERN
        ):
            continue

        for bank_string, entries in (
            GLOBAL_MAPPING.items()
        ):

            bank = int(bank_string, 16)

            for code_string, character in (
                entries.items()
            ):

                if not isinstance(
                    character, str
                ):
                    continue

                if len(character) != 1:
                    continue

                code = int(
                    code_string,
                    16
                )

                checksum = lookup_glyph(
                    resource_id,
                    bank,
                    code
                )

                if checksum is not None:

                    PROVISIONAL_SETS[
                        checksum
                    ].add(character)

PROVISIONAL = {
    checksum: next(iter(characters))

    for checksum, characters
    in PROVISIONAL_SETS.items()

    if len(characters) == 1
}

# ==================================================
# GENERATE LOCAL DICTIONARIES
# ==================================================

LOCAL_MAPS = {}

for resource_id in RESOURCES:

    local_map = {}

    for bank in BANK_OFFSETS:

        entries = {}

        for code in range(1, 256):

            checksum = lookup_glyph(
                resource_id,
                bank,
                code
            )

            if checksum is None:
                continue

            character = KNOWN.get(
                checksum
            )

            confidence = (
                "Manual glyph label"
            )

            if character is None:

                character = PROVISIONAL.get(
                    checksum
                )

                confidence = (
                    "Provisional global label"
                )

            if character is None:

                confidence = "Unknown"

            entries[f"{code:02X}"] = {
                "glyph_id":
                    GLYPH_IDS[checksum],

                "sha256":
                    checksum,

                "character":
                    character,

                "confidence":
                    confidence
            }

        local_map[
            f"{bank:02X}"
        ] = entries

    LOCAL_MAPS[
        resource_id
    ] = local_map

    write_json(
        OUT
        / "Local_Dictionaries"
        / f"{resource_id}.json",
        local_map
    )

print("Local dictionaries generated.")

# ==================================================
# CANDIDATE ESMD PAYLOAD STRUCTURE
# ==================================================

def message_blocks(payload):

    if not payload.startswith(b"ESMD"):

        return [{
            "start": 0,
            "end": len(payload),
            "id": None,
            "format": "Raw candidate"
        }]

    blocks = []

    position = 4

    while position + 8 <= len(payload):

        length = int.from_bytes(
            payload[
                position:position + 4
            ],
            "little"
        )

        message_id = int.from_bytes(
            payload[
                position + 4:position + 8
            ],
            "little"
        )

        start = position + 8
        end = start + length

        if (
            length == 0
            or end > len(payload)
        ):
            break

        blocks.append({
            "start": start,
            "end": end,
            "id": message_id,
            "format": "Candidate ESMD block"
        })

        position = end

    # Accept the inferred block structure only
    # if it accounts for the payload.

    if blocks and position == len(payload):

        return blocks

    if (
        blocks
        and not any(payload[position:])
    ):

        return blocks

    # Fallback: preserve the original scanning
    # behaviour instead of discarding data.

    return [{
        "start": 0,
        "end": len(payload),
        "id": None,
        "format": "Unresolved ESMD structure"
    }]


BLOCK_REPORT = []

# ==================================================
# EXPERIMENTAL MESSAGE DECODER
# ==================================================

TOKEN_REPORT = []

DECODED_RESOURCES = {}

GLYPH_USAGE = Counter()

for number, (resource_id, data) in enumerate(
    RESOURCES.items(),
    1
):

    payload = data["Payload.bin"]

    blocks = message_blocks(payload)

    tokens = []

    for block in blocks:

        BLOCK_REPORT.append({
            "resource_id":
                resource_id,

            "resource":
                resource_label(resource_id),

            "message_id":
                block["id"],

            "start":
                f"0x{block['start']:X}",

            "end_exclusive":
                f"0x{block['end']:X}",

            "length":
                block["end"] - block["start"],

            "format":
                block["format"]
        })

        if tokens:

            tokens.append({
                "offset":
                    block["start"],
                "text":
                    "\n\n",
                "type":
                    "Boundary"
            })

        bank = 0x40

        position = block["start"]

        while position < block["end"]:

            value = payload[position]

            if value == 0:

                if position + 1 >= block["end"]:

                    tokens.append({
                        "offset": position,
                        "text": "[00]",
                        "type": "Control"
                    })

                    break

                command = payload[
                    position + 1
                ]

                # Consume complete control commands
                # before checking for bank switches.

                if command in ESMD_PARAMETER_LENGTHS:

                    expected = (
                        ESMD_PARAMETER_LENGTHS[command]
                    )

                    if position + 2 < block["end"]:

                        declared = payload[position + 2]

                        command_end = (
                            position + 3 + declared
                        )

                        if (
                            declared == expected
                            and command_end <= block["end"]
                        ):

                            parameters = payload[
                                position + 3:
                                command_end
                            ]

                            control_key = (
                                f"{command:02X}"
                            )

                            ESMD_CONTROL_COUNTS[
                                control_key
                            ] = (
                                ESMD_CONTROL_COUNTS.get(
                                    control_key, 0
                                ) + 1
                            )

                            tokens.append({
                                "offset": position,
                                "text": (
                                    f"[CTRL:{command:02X}"
                                    f":{parameters.hex().upper()}]"
                                ),
                                "type": "Control"
                            })

                            position = command_end

                            continue

                        else:

                            mismatch_key = (
                                f"{command:02X}:"
                                f"{declared:02X}"
                            )

                            ESMD_CONTROL_MISMATCHES[
                                mismatch_key
                            ] = (
                                ESMD_CONTROL_MISMATCHES.get(
                                    mismatch_key, 0
                                ) + 1
                            )

                if command in (
                    0x40,
                    0x41,
                    0x42
                ):

                    bank = command

                    tokens.append({
                        "offset":
                            position,
                        "text":
                            f"[BANK:{bank:02X}]",
                        "type":
                            "Bank"
                    })

                elif command == 0:

                    tokens.append({
                        "offset":
                            position,
                        "text":
                            "\n",
                        "type":
                            "Boundary"
                    })

                else:

                    tokens.append({
                        "offset":
                            position,
                        "text":
                            f"[CTRL:{command:02X}]",
                        "type":
                            "Control"
                    })

                position += 2

                continue

            checksum = lookup_glyph(
                resource_id,
                bank,
                value
            )

            character = None

            glyph_id = ""

            confidence = "Unknown"

            if checksum is not None:

                glyph_id = GLYPH_IDS[
                    checksum
                ]

                GLYPH_USAGE[
                    checksum
                ] += 1

                if checksum in KNOWN:

                    character = KNOWN[
                        checksum
                    ]

                    confidence = (
                        "Manual glyph label"
                    )

                elif checksum in PROVISIONAL:

                    character = PROVISIONAL[
                        checksum
                    ]

                    confidence = (
                        "Provisional label"
                    )

            if character is None:

                if glyph_id:

                    character = (
                        f"[{glyph_id}]"
                    )

                else:

                    character = (
                        f"[{bank:02X}:{value:02X}]"
                    )

            token = {
                "offset":
                    position,

                "text":
                    character,

                "type":
                    "Glyph",

                "bank":
                    f"{bank:02X}",

                "byte":
                    f"{value:02X}",

                "glyph_id":
                    glyph_id,

                "confidence":
                    confidence
            }

            tokens.append(token)

            TOKEN_REPORT.append({
                "resource_id":
                    resource_id,

                "resource":
                    resource_label(
                        resource_id
                    ),

                "message_id":
                    block["id"],

                **token
            })

            position += 1

    decoded = "".join(
        token["text"]
        for token in tokens
    )

    DECODED_RESOURCES[
        resource_id
    ] = tokens

    destination = (
        OUT
        / "Decoded_Messages"
        / f"{resource_id}.txt"
    )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    destination.write_text(
        f"RESOURCE: "
        f"{resource_label(resource_id)}\n"

        f"HASH: {resource_id}\n"

        f"PAYLOAD SIZE: "
        f"{len(payload)}\n\n"

        "EXPERIMENTAL JAPANESE "
        "TRANSCRIPT:\n\n"

        + decoded

        + "\n\nENGLISH TRANSLATION:\n"

        "Pending verified transcription.",

        encoding="utf-8"
    )

    if (
        number % 20 == 0
        or number == len(RESOURCES)
    ):

        print(
            f"Decoded messages: "
            f"{number}/{len(RESOURCES)}"
        )

write_csv(
    OUT / "Decoded_Glyph_Tokens.csv",
    TOKEN_REPORT,
    [
        "resource_id",
        "resource",
        "message_id",
        "offset",
        "bank",
        "byte",
        "glyph_id",
        "text",
        "confidence"
    ]
)

write_csv(
    OUT / "message_blocks.csv",
    BLOCK_REPORT,
    [
        "resource_id",
        "resource",
        "message_id",
        "start",
        "end_exclusive",
        "length",
        "format"
    ]
)

# ==================================================
# SEARCH RECOVERED JAPANESE TEXT
# ==================================================

FINDINGS = []

for resource_id, tokens in (
    DECODED_RESOURCES.items()
):

    stream = []
    offsets = []
    confidences = []

    for token in tokens:

        if token["type"] == "Bank":
            continue

        if token["type"] != "Glyph":

            stream.append("\n")

            offsets.append(
                token["offset"]
            )

            confidences.append(
                "Control"
            )

            continue

        text = token["text"]

        if text.startswith("["):

            stream.append("\uFFFD")

            offsets.append(
                token["offset"]
            )

            confidences.append(
                "Unknown"
            )

            continue

        for character in text:

            stream.append(
                character
            )

            offsets.append(
                token["offset"]
            )

            confidences.append(
                token["confidence"]
            )

    decoded = "".join(stream)

    for category, terms in TARGETS.items():

        for japanese, english in terms.items():

            cursor = 0

            while True:

                index = decoded.find(
                    japanese,
                    cursor
                )

                if index < 0:
                    break

                cursor = index + 1

                end = index + len(
                    japanese
                )

                context_start = max(
                    0,
                    index - 100
                )

                context_end = min(
                    len(decoded),
                    end + 100
                )

                match_confidence = (
                    confidences[index:end]
                )

                manual_labels = all(
                    confidence
                    == "Manual glyph label"

                    for confidence
                    in match_confidence
                )

                assessment = (
                    "Manual glyph labels; "
                    "context requires review"

                    if manual_labels

                    else

                    "Provisional glyph candidate"
                )

                FINDINGS.append({
                    "resource_id":
                        resource_id,

                    "resource":
                        resource_label(
                            resource_id
                        ),

                    "category":
                        category,

                    "japanese":
                        japanese,

                    "english":
                        english,

                    "offset":
                        f"0x{offsets[index]:X}",

                    "end_offset":
                        f"0x{offsets[end - 1]:X}",

                    "japanese_context":
                        decoded[
                            context_start:
                            context_end
                        ],

                    "english_context":
                        "",

                    "assessment":
                        assessment
                })

write_csv(
    OUT / "Recovered_FE_References.csv",
    FINDINGS,
    [
        "resource_id",
        "resource",
        "category",
        "japanese",
        "english",
        "offset",
        "end_offset",
        "japanese_context",
        "english_context",
        "assessment"
    ]
)

write_json(
    OUT / "references.json",
    FINDINGS
)

print(
    f"Recovered reference candidates: "
    f"{len(FINDINGS)}"
)

# ==================================================
# COMBINED DECODED MESSAGE REPORT
# ==================================================

combined = []

for resource_id, tokens in (
    DECODED_RESOURCES.items()
):

    combined.append(
        "=" * 70
    )

    combined.append(
        resource_label(resource_id)
    )

    combined.append(
        resource_id
    )

    combined.append(
        "=" * 70
    )

    combined.append(
        "".join(
            token["text"]
            for token in tokens
        )
    )

    combined.append("")

(
    OUT / "messages.txt"
).write_text(
    "\n".join(combined),
    encoding="utf-8"
)

# ==================================================
# PRIORITISE UNKNOWN GLYPHS BY ACTUAL TEXT USE
# ==================================================

unknown_rows = []

for row in POSITION_ROWS:

    checksum = row["sha256"]

    if checksum in KNOWN:
        continue

    unknown_rows.append({
        **row,
        "message_usage":
            GLYPH_USAGE.get(
                checksum,
                0
            )
    })

unknown_rows.sort(
    key=lambda row: (
        row["message_usage"],
        row["occurrences"]
    ),
    reverse=True
)

write_csv(
    OUT / "unknown_glyphs.csv",
    unknown_rows,
    [
        "glyph_id",
        "sha256",
        "message_usage",
        "occurrences",
        "resources",
        "different_positions",
        "positions"
    ]
)

unknown_items = []

for row in unknown_rows:

    unknown_items.append((
        row["sha256"],
        row["glyph_id"],
        f"Uses={row['message_usage']}"
    ))

# ==================================================
# CONTACT SHEET GENERATOR
# ==================================================

def contact_sheet(
    items,
    destination,
    columns=12
):

    if not items:
        return

    try:

        cell_width = 100

        cell_height = 88

        rows = (
            len(items) + columns - 1
        ) // columns

        image = Image.new(
            "RGB",
            (
                columns * cell_width,
                rows * cell_height
            ),
            "white"
        )

        draw = ImageDraw.Draw(image)

        for number, item in enumerate(items):

            checksum, label, subtitle = item

            x = (
                number % columns
            ) * cell_width

            y = (
                number // columns
            ) * cell_height

            glyph = GLYPH_IMAGES[
                checksum
            ].resize(
                (48, 48),
                Image.Resampling.NEAREST
            )

            image.paste(
                glyph.convert("RGB"),
                (x + 24, y + 2)
            )

            draw.text(
                (x + 8, y + 54),
                label,
                fill="black"
            )

            draw.text(
                (x + 8, y + 68),
                subtitle,
                fill="black"
            )

        safe_save_image(
            image,
            destination
        )

    except Exception as error:

        IMAGE_ERRORS.append({
            "destination":
                str(destination),

            "error":
                str(error),

            "traceback":
                traceback.format_exc(),

            "status":
                "Contact sheet skipped"
        })

        print(
            f"Contact sheet skipped: "
            f"{destination}"
        )


# ==================================================
# LEWYN CALIBRATION
# ==================================================

CALIBRATION = []

for resource_id, data in RESOURCES.items():

    payload = data["Payload.bin"]

    if payload[0x25:0x29] != LEWYN_PATTERN:
        continue

    for shift in INDEX_SHIFTS:

        items = []

        readings = []

        for code, expected in zip(
            LEWYN_PATTERN,
            "レヴィン"
        ):

            checksum = lookup_glyph(
                resource_id,
                0x40,
                code,
                shift
            )

            if checksum is None:

                readings.append({
                    "byte":
                        f"{code:02X}",

                    "expected":
                        expected,

                    "glyph_id":
                        None
                })

                continue

            glyph_id = GLYPH_IDS[
                checksum
            ]

            readings.append({
                "byte":
                    f"{code:02X}",

                "expected":
                    expected,

                "glyph_id":
                    glyph_id,

                "sha256":
                    checksum,

                "current_label":
                    KNOWN.get(
                        checksum,
                        ""
                    )
            })

            items.append((
                checksum,
                glyph_id,
                f"BYTE {code:02X}"
            ))

        contact_sheet(
            items,
            OUT
            / "Calibration"
            / (
                resource_id[:12]
                + f"_Shift_{shift:+d}.png"
            ),
            columns=4
        )

        CALIBRATION.append({
            "resource_id":
                resource_id,

            "resource":
                resource_label(
                    resource_id
                ),

            "shift":
                shift,

            "expected_japanese":
                "レヴィン",

            "english":
                "Lewyn",

            "readings":
                readings
        })

write_json(
    OUT / "calibration.json",
    CALIBRATION
)

# ==================================================
# GENERATE PRIORITY GLYPH SHEET
# ==================================================

contact_sheet(
    unknown_items[:PAGE_SIZE],
    OUT / "unknown_glyphs.png"
)

# ==================================================
# GENERATE ALL UNKNOWN GLYPH PAGES
#
# Images are generated AFTER the main reports.
# A failed image save cannot destroy the
# completed dialogue and reference analysis.
# ==================================================

if GENERATE_UNKNOWN_GLYPH_PAGES:

    print(
        "Generating unknown glyph contact sheets."
    )

    for page, start in enumerate(
        range(
            0,
            len(unknown_items),
            PAGE_SIZE
        ),
        1
    ):

        destination = (
            OUT
            / "Unknown_Glyphs"
            / f"Page_{page:04d}.png"
        )

        contact_sheet(
            unknown_items[
                start:start + PAGE_SIZE
            ],
            destination
        )

        print(
            f"Contact sheet processed: "
            f"Page {page}"
        )

# ==================================================
# GLYPH DECODING COVERAGE
# ==================================================

known_tokens = sum(
    row["confidence"]
    == "Manual glyph label"

    for row in TOKEN_REPORT
)

provisional_tokens = sum(
    row["confidence"]
    == "Provisional label"

    for row in TOKEN_REPORT
)

unknown_tokens = sum(
    row["confidence"]
    == "Unknown"

    for row in TOKEN_REPORT
)

total_tokens = len(TOKEN_REPORT)

coverage = (
    round(
        known_tokens
        / total_tokens
        * 100,
        2
    )

    if total_tokens
    else 0
)

# ==================================================
# MASTER REPORT
# ==================================================

REPORT = {
    "resources":
        len(RESOURCES),

    "font_resources_processed":
        len(RESOURCE_GLYPHS),

    "nonblank_glyph_instances":
        sum(
            len(occurrences)

            for occurrences
            in EXACT_GROUPS.values()
        ),

    "unique_exact_glyphs":
        len(EXACT_GROUPS),

    "unique_shape_groups":
        len(SHAPE_GROUPS),

    "glyphs_at_multiple_positions":
        sum(
            row["different_positions"] > 1

            for row in POSITION_ROWS
        ),

    "verified_glyph_labels":
        len(KNOWN),

    "provisional_glyph_labels":
        len(PROVISIONAL),

    "unknown_glyphs":
        len(unknown_items),

    "total_candidate_message_tokens":
        total_tokens,

    "manually_labelled_message_tokens":
        known_tokens,

    "provisional_message_tokens":
        provisional_tokens,

    "unknown_message_tokens":
        unknown_tokens,

    "manual_token_coverage_percent":
        coverage,

    "historical_search_terms":
        sum(
            len(terms)

            for terms in TARGETS.values()
        ),

    "recovered_reference_candidates":
        len(FINDINGS),

    "references_by_category":
        dict(
            Counter(
                finding["category"]

                for finding in FINDINGS
            )
        ),

    "calibration_candidates":
        len(CALIBRATION),

    "message_blocks":
        len(BLOCK_REPORT),

    "image_save_errors":
        len(IMAGE_ERRORS),

    "errors":
        ERRORS,

    "limitations": [
        "Font layout remains a candidate.",

        "Byte-to-glyph alignment is not fully "
        "verified across every font bank.",

        "ESMD block structure is inferred.",

        "ESMD control codes are not fully decoded.",

        "Manual glyph labels may contain "
        "transcription errors."
    ]
}


REPORT["decoder_version"] = (
    "Extended control-aware ESMD"
)

REPORT["esmd_parameter_lengths"] = {
    f"{key:02X}": value
    for key, value
    in ESMD_PARAMETER_LENGTHS.items()
}

REPORT["esmd_commands_consumed"] = sum(
    ESMD_CONTROL_COUNTS.values()
)

REPORT["esmd_commands_by_opcode"] = (
    ESMD_CONTROL_COUNTS
)

REPORT["esmd_parameter_mismatches"] = (
    ESMD_CONTROL_MISMATCHES
)

write_json(
    OUT / "commands.json",
    {
        "parameter_lengths":
            REPORT["esmd_parameter_lengths"],

        "commands_consumed":
            REPORT["esmd_commands_consumed"],

        "commands_by_opcode":
            ESMD_CONTROL_COUNTS,

        "parameter_mismatches":
            ESMD_CONTROL_MISMATCHES,
    }
)

write_json(
    OUT / "summary.json",
    REPORT
)

write_json(
    OUT / "Errors.json",
    ERRORS
)

write_json(
    OUT / "image_errors.json",
    IMAGE_ERRORS
)

# ==================================================
# FINAL SUMMARY
# ==================================================

print()
print("=" * 60)
print("GLYPH RECONSTRUCTION COMPLETE")
print("=" * 60)

for key, value in REPORT.items():

    if isinstance(
        value,
        (str, int, float)
    ):

        print(
            f"{key}: {value}"
        )

print()
print(f"Output directory: {OUT}")
