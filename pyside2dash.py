# -*- coding: utf-8 -*-

import logging
import plistlib
import shutil
import sqlite3
from multiprocessing import Pool
from pathlib import Path

from bs4 import BeautifulSoup

# 配置参数
docset_folder = Path("./Qt_for_Python_6.docset")
num_worker = 16

# 设置日志
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def normalize_path(path_str):
    """标准化路径为统一的 POSIX 格式"""
    if path_str.startswith("http"):
        return path_str

    # 统一使用正斜杠
    path_str = path_str.replace("\\", "/")

    # 处理路径中的重复和错误替换
    path_str = path_str.replace("qtforpython", "qtforpython-6")
    path_str = path_str.replace("qtforpython-6-6", "qtforpython-6")

    # 移除开头的 ./
    path_str = path_str.lstrip("./")

    # 确保路径以正确的格式开头
    if not path_str.startswith("qtforpython-6/"):
        path_str = f"qtforpython-6/{path_str.lstrip('/')}"

    return path_str


# guides_1
def get_guides_1():
    """获取第一级指南"""
    try:
        soup = BeautifulSoup(
            Path("./doc.qt.io/qtforpython-6/index.html").open(encoding="utf-8"), "lxml"
        )
        i = soup.find_all("li", class_="toctree-l1")
        for x in i:
            line = x.contents[0]
            if not str(line["href"]).startswith("https://doc.qt.io"):
                path = normalize_path(str(Path("qtforpython-6") / line["href"]))
                yield line.get_text(), "Guide", path
    except Exception as e:
        logging.error(f"Error in get_guides_1: {e}")


# guides_2
def get_guides_2():
    """获取第二级指南"""
    try:
        soup = BeautifulSoup(
            Path("./doc.qt.io/qtforpython-6/contents.html").open(encoding="utf-8"),
            "lxml",
        )
        i = soup.find_all("li", class_="toctree-l2")
        for x in i:
            line = x.contents[0]
            if not str(line["href"]).startswith("https://doc.qt.io"):
                path = normalize_path(str(Path("qtforpython-6") / line["href"]))
                yield line.get_text(), "Guide", path
    except Exception as e:
        logging.error(f"Error in get_guides_2: {e}")


# guides_3
def get_guides_3():
    """获取第三级指南"""
    try:
        soup = BeautifulSoup(
            Path("./doc.qt.io/qtforpython-6/tutorials/index.html").open(
                encoding="utf-8"
            ),
            "lxml",
        )
        i = soup.find_all("li", class_="toctree-l2")
        for x in i:
            line = x.contents[0]
            if not str(line["href"]).startswith("https://doc.qt.io"):
                if "tutorials" in line["href"]:
                    path = normalize_path(str(Path("qtforpython-6") / line["href"]))
                    yield line.get_text(), "Guide", path
    except Exception as e:
        logging.error(f"Error in get_guides_3: {e}")


# modules
def get_modules():
    """获取模块列表"""
    try:
        soup = BeautifulSoup(
            Path("./doc.qt.io/qtforpython-6/modules.html").open(encoding="utf-8"),
            "lxml",
        )
        i = soup.find_all("li", class_="toctree-l3")
        for x in i:
            line = x.contents[0]
            if not str(line["href"]).startswith("https://doc.qt.io"):
                if "tutorials" not in line["href"]:
                    path = normalize_path(str(Path("qtforpython-6") / line["href"]))
                    yield line.get_text().lstrip("PySide6."), "Module", path
    except Exception as e:
        logging.error(f"Error in get_modules: {e}")


# classes
def get_classes(modules: list):
    """根据模块获取类列表"""
    res_ = []
    for name, type_, module_path in modules:
        try:
            # 使用标准化的路径
            file_path = Path("./doc.qt.io") / normalize_path(module_path)
            if not file_path.exists():
                # 尝试不同的路径变体
                alt_path = Path("./doc.qt.io") / module_path.replace("\\", "/")
                if alt_path.exists():
                    file_path = alt_path
                else:
                    logging.warning(f"Module file not found: {file_path}")
                    continue

            soup = BeautifulSoup(file_path.open(encoding="utf-8"), "lxml")
            i = soup.find_all("li", class_="toctree-l4")
            for x in i:
                line = x.contents[0]
                if not str(line["href"]).startswith("https://doc.qt.io"):
                    # 构建相对路径
                    parent_dir = Path(module_path).parent
                    class_path = normalize_path(str(parent_dir / line["href"]))
                    res_.append((line.get_text(), "Class", class_path))
        except Exception as e:
            logging.error(f"Error processing module {module_path}: {e}")
    return res_


# function
def functions_single(c):
    """获取单个类的函数列表"""
    items = {
        "functions": "Function",
        "static-functions": "Function",
        "virtual-functions": "Function",
        "signals": "Provider",
        "slots": "Operator",
    }
    res_ = []

    try:
        name, type_, class_path = c
        # 标准化类路径
        normalized_class_path = normalize_path(class_path)

        # 构建文件路径（移除锚点和参数）
        file_path_str = normalized_class_path.split("@")[0].split("#")[0]
        file_path = Path("./doc.qt.io") / file_path_str

        if not file_path.exists():
            logging.warning(f"Class file not found: {file_path}")
            return res_

        soup = BeautifulSoup(file_path.open(encoding="utf-8"), "lxml")
        body = soup.find("body")
        if not body:
            logging.warning(f"No body found in {file_path}")
            return res_

        synopsis = body.find(id="synopsis")

        if not synopsis:
            logging.warning(f"{class_path} doesn't have synopsis")
            return res_

        for tag in synopsis.find_all(True):
            if tag.has_attr("id"):
                if tag["id"] in items:
                    t = items[tag["id"]]
                else:
                    t = "Function"

                i = tag.find_all("a", class_="reference internal")
                for x in i:
                    if not str(x["href"]).startswith("https://doc.qt.io"):
                        # 构建函数路径
                        parent_dir = Path(normalized_class_path).parent
                        function_path = normalize_path(str(parent_dir / x["href"]))
                        res_.append((x.get_text(), t, function_path))

    except Exception as e:
        logging.error(f"Error processing class {c}: {e}")

    return res_


def get_functions(classes: list):
    """并行获取所有类的函数"""
    with Pool(num_worker) as p:
        res = p.map(functions_single, classes)
    res = [item for items in res for item in items]
    return res


# deduplicate
def deduplicate(items: list, name: str):
    """去重"""
    set_items = set(items)
    print(
        "The number of {} is {}, and the number is {} after removing duplicated items.".format(
            name, len(items), len(set_items)
        )
    )
    return list(set_items)


def generate_docset():
    """生成文档集结构"""
    if docset_folder.exists():
        shutil.rmtree(docset_folder)

    # 复制文档文件
    print("Copying documents...")
    shutil.copytree(Path("./doc.qt.io"), docset_folder / "Contents/Resources/Documents")

    # 创建 Info.plist
    info_plist = dict(
        CFBundleIdentifier="qtforpython-6",
        CFBundleName="Qt for Python 6",
        DocSetPlatformFamily="qtforpython-6",
        isDashDocset=True,
        dashIndexFilePath="qtforpython-6/index.html",
        isJavaScriptEnabled=True,
    )
    with (docset_folder / "Contents/Info.plist").open("wb") as f:
        plistlib.dump(info_plist, f)

    print("Docset structure generated.")


def write_to_sqlite(doc_set: list):
    """写入 SQLite 索引"""
    print("Writing to sqlite.... It may take seconds... Please wait...")

    # 确保目录存在
    (docset_folder / "Contents/Resources").mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(docset_folder / "Contents/Resources/docSet.dsidx"))
    cur = conn.cursor()

    try:
        cur.execute("DROP TABLE searchIndex;")
    except sqlite3.OperationalError:
        pass

    cur.execute(
        "CREATE TABLE searchIndex (id INTEGER PRIMARY KEY, name TEXT, type TEXT, path TEXT);"
    )
    cur.execute("CREATE UNIQUE INDEX anchor ON searchIndex (name, type, path);")

    # 写入数据前再次标准化路径
    normalized_docs = []
    for name, type_, path in doc_set:
        normalized_path = normalize_path(path)
        normalized_docs.append((name, type_, normalized_path))

    for item in normalized_docs:
        cur.execute(
            "INSERT OR IGNORE INTO searchIndex (name, type, path) VALUES (?,?,?)",
            item,
        )
        print(f"Added: {item[0]} ({item[1]}) -> {item[2]}")

    conn.commit()
    conn.close()
    print(f"SQLite index created with {len(normalized_docs)} entries.")


def check_docset_structure():
    """检查生成的文档集结构"""
    print("\nChecking docset structure...")

    required_files = [
        "Contents/Info.plist",
        "Contents/Resources/docSet.dsidx",
        "Contents/Resources/Documents/qtforpython-6/index.html",
    ]

    for file_path in required_files:
        full_path = docset_folder / file_path
        if full_path.exists():
            print(f"✓ {file_path}")
        else:
            print(f"✗ {file_path} - MISSING")


if __name__ == "__main__":
    print("Starting Qt for Python 6 docset generation...")

    # 收集文档条目
    print("Collecting guides...")
    guides_1 = list(get_guides_1())
    guides_2 = list(get_guides_2())
    guides_3 = list(get_guides_3())

    guides = []
    guides.extend(guides_1)
    guides.extend(guides_2)
    guides.extend(guides_3)
    guides = deduplicate(guides, "guides")

    print("Collecting modules...")
    modules = list(get_modules())
    modules = deduplicate(modules, "modules")

    print("Collecting classes...")
    classes = list(get_classes(modules))
    classes = deduplicate(classes, "classes")

    print("Collecting functions...")
    functions = get_functions(classes)
    functions = deduplicate(functions, "functions")

    # 合并所有文档条目
    docs = []
    docs.extend(guides)
    docs.extend(modules)
    docs.extend(classes)
    docs.extend(functions)

    print(f"Total entries collected: {len(docs)}")

    # 生成文档集
    print("Generating docset...")
    generate_docset()

    # 写入索引
    write_to_sqlite(docs)

    # 检查最终结构
    check_docset_structure()

    print("\n✅ Done! Docset generated successfully.")
    print(f"📁 Docset location: {docset_folder.absolute()}")
    print("🚀 You can now copy this folder to your Zeal docsets directory.")
