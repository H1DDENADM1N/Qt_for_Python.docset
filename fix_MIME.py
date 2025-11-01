#!/usr/bin/env python3
import re
import shutil
from pathlib import Path


def fix_docset_mime_issue(docset_path):
    """修复docset中的MIME类型问题"""
    docset_path = Path(docset_path)

    if not docset_path.exists():
        print(f"错误: 找不到docset目录: {docset_path}")
        return

    print(f"开始修复docset: {docset_path.name}")

    # 探索docset结构
    explore_docset_structure(docset_path)

    # 尝试不同的可能位置
    static_dirs = find_static_dirs(docset_path)

    if not static_dirs:
        print("错误: 找不到任何静态文件目录")
        return

    # 处理所有找到的静态文件目录
    for static_dir in static_dirs:
        print(f"处理静态文件目录: {static_dir.relative_to(docset_path)}")
        fix_static_files(static_dir)

    # 修复HTML引用
    html_files = find_html_files(docset_path)
    if html_files:
        fix_html_references(html_files, docset_path)
    else:
        print("警告: 找不到任何HTML文件")

    print("修复完成！")


def explore_docset_structure(docset_path):
    """探索docset的结构"""
    print("探索docset结构...")

    # 列出所有子目录
    for item in docset_path.rglob("*"):
        if item.is_dir():
            print(f"目录: {item.relative_to(docset_path)}")

    # 列出所有HTML文件（最多显示10个）
    html_files = list(docset_path.rglob("*.html"))
    print(f"找到 {len(html_files)} 个HTML文件")
    for html_file in html_files[:10]:
        print(f"  HTML: {html_file.relative_to(docset_path)}")

    # 列出所有CSS文件（最多显示10个）
    css_files = list(docset_path.rglob("*.css"))
    print(f"找到 {len(css_files)} 个CSS文件")
    for css_file in css_files[:10]:
        print(f"  CSS: {css_file.relative_to(docset_path)}")


def find_static_dirs(docset_path):
    """查找所有可能的静态文件目录"""
    possible_names = ["_static", "static", "resources", "Resources", "assets"]
    static_dirs = []

    for name in possible_names:
        for dir_path in docset_path.rglob(name):
            if dir_path.is_dir():
                static_dirs.append(dir_path)

    # 如果没有找到标准名称的目录，查找包含CSS文件的目录
    if not static_dirs:
        css_dirs = set()
        for css_file in docset_path.rglob("*.css"):
            css_dirs.add(css_file.parent)
        static_dirs = list(css_dirs)

    return static_dirs


def find_html_files(docset_path):
    """查找所有HTML文件"""
    return list(docset_path.rglob("*.html"))


def fix_static_files(static_dir):
    """复制带版本参数的文件到无版本参数的文件名"""
    files_processed = 0

    # 查找所有带版本参数的文件
    for file_path in static_dir.rglob("*"):
        if file_path.is_file() and "@v=" in file_path.name:
            # 创建无版本参数的文件名
            base_name = re.sub(r"@v=[a-f0-9]+", "", file_path.name)
            new_path = file_path.parent / base_name

            # 如果目标文件不存在，则复制
            if not new_path.exists():
                try:
                    shutil.copy2(file_path, new_path)
                    files_processed += 1
                    print(f"  复制文件: {file_path.name} -> {base_name}")
                except Exception as e:
                    print(f"  复制文件失败 {file_path}: {e}")

    print(f"  共处理 {files_processed} 个静态文件")


def fix_html_references(html_files, docset_path):
    """修复所有HTML文件中的引用"""
    files_processed = 0

    for html_file in html_files:
        try:
            # 读取文件内容
            content = html_file.read_text(encoding="utf-8")
            original_content = content

            # 修复CSS引用 - 尝试不同的路径模式
            patterns = [
                r'(href=[\'"][^\'"]*?\.css)@v=[a-f0-9]+',
                r'(href=[\'"]_static/[^\'"]*?\.css)@v=[a-f0-9]+',
                r'(href=[\'"]static/[^\'"]*?\.css)@v=[a-f0-9]+',
            ]

            for pattern in patterns:
                content = re.sub(pattern, r"\1", content)

            # 修复JS引用 - 尝试不同的路径模式
            js_patterns = [
                r'(src=[\'"][^\'"]*?\.js)@v=[a-f0-9]+',
                r'(src=[\'"]_static/[^\'"]*?\.js)@v=[a-f0-9]+',
                r'(src=[\'"]static/[^\'"]*?\.js)@v=[a-f0-9]+',
            ]

            for pattern in js_patterns:
                content = re.sub(pattern, r"\1", content)

            # 如果内容有变化，则写入文件
            if content != original_content:
                html_file.write_text(content, encoding="utf-8")
                files_processed += 1
                print(f"修复引用: {html_file.relative_to(docset_path)}")

        except Exception as e:
            print(f"处理HTML文件失败 {html_file}: {e}")

    print(f"共修复 {files_processed} 个HTML文件")


def find_docsets(search_path=None):
    """查找指定路径下的所有docset文件"""
    if search_path is None:
        # 默认搜索常见位置
        search_paths = [
            Path.home() / "AppData/Local/Zeal/Zeal/docsets",  # Windows
            Path.home() / ".local/share/Zeal/Zeal/docsets",  # Linux
            Path.home() / "Library/Application Support/Zeal/Zeal/docsets",  # Mac
        ]
    else:
        search_paths = [Path(search_path)]

    docsets = []
    for base_path in search_paths:
        if base_path.exists():
            for docset in base_path.glob("*.docset"):
                docsets.append(docset)

    return docsets


def interactive_fix():
    """交互式修复工具"""
    docsets = find_docsets()

    if not docsets:
        print("未找到任何docset文件")
        custom_path = input("请输入docset路径: ").strip()
        if custom_path:
            docsets = [Path(custom_path)]
        else:
            return

    print("\n找到以下docset:")
    for i, docset in enumerate(docsets, 1):
        print(f"{i}. {docset.name}")

    print(f"{len(docsets) + 1}. 手动输入路径")

    try:
        choice = int(input("\n请选择要修复的docset (输入数字): "))

        if 1 <= choice <= len(docsets):
            selected_docset = docsets[choice - 1]
        elif choice == len(docsets) + 1:
            custom_path = input("请输入docset完整路径: ").strip()
            selected_docset = Path(custom_path)
        else:
            print("无效选择")
            return

        if selected_docset.exists():
            fix_docset_mime_issue(selected_docset)
        else:
            print(f"路径不存在: {selected_docset}")

    except (ValueError, IndexError):
        print("无效输入")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        # 命令行参数指定docset路径
        docset_path = sys.argv[1]
        fix_docset_mime_issue(docset_path)
    else:
        # 交互式模式
        interactive_fix()
