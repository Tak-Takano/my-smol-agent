
from smolagents import tool
import os
from pathlib import Path
from docx import Document as DocxDocument
from openpyxl import load_workbook
import pdfplumber
from pptx import Presentation
import datetime
import shutil
from typing import Any

# ==================== ファイルシステム操作ツール ====================

@tool
def list_directory(path: str = ".") -> str:
    """
    指定されたディレクトリの構造をツリー形式で表示します。
    プロジェクト構造をLLMが認識するために使用されます。
    
    Args:
        path: 対象ディレクトリパス（デフォルト: カレントディレクトリ）
    
    Returns:
        ツリー形式のディレクトリ構造
    """
    def build_tree(directory: str, prefix: str = "", max_depth: int = 5, current_depth: int = 0) -> list:
        if current_depth >= max_depth:
            return []
        
        items = []
        try:
            entries = sorted(os.listdir(directory))
            # .gitignore的なファイル/フォルダを除外
            exclude = {'.git', '__pycache__', '.pytest_cache', 'node_modules', '.venv', 'venv', '.env'}
            entries = [e for e in entries if (e not in exclude and not e.startswith('.'))]
            
            for i, entry in enumerate(entries):
                full_path = os.path.join(directory, entry)
                is_last = i == len(entries) - 1
                current_prefix = "└── " if is_last else "├── "
                next_prefix = "    " if is_last else "│   "
                
                if os.path.isdir(full_path):
                    items.append(f"{prefix}{current_prefix}{entry}/")
                    items.extend(build_tree(full_path, prefix + next_prefix, max_depth, current_depth + 1))
                else:
                    items.append(f"{prefix}{current_prefix}{entry}")
        except PermissionError:
            pass
        
        return items
    
    tree_lines = [Path(path).name + "/"] + build_tree(path)
    return "\n".join(tree_lines)


@tool
def read_file(filepath: str) -> str:
    """
    ファイルの内容を読み込みます。
    既存コードの構造や規約を学習するために使用されます。
    
    Args:
        filepath: 読み込むファイルのパス
    
    Returns:
        ファイルの内容
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        return f"[ファイル: {filepath}]\n{content}"
    except FileNotFoundError:
        return f"❌ エラー: ファイル '{filepath}' が見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"


@tool
def write_file(filepath: str, content: str) -> str:
    """
    ファイルにコードを生成・書き込みます。
    必要なディレクトリ構造は自動的に作成されます。

    既存ファイルがある場合は、同じディレクトリにバックアップを作成してから上書きします。
    バックアップ名: {stem}.bk_YYYYmmdd_HHMMSS{suffix}

    Args:
        filepath: 書き込むファイルのパス
        content: ファイルに書き込む内容

    Returns:
        実行結果メッセージ
    """
    try:
        path = Path(filepath)

        # ディレクトリを作成
        parent_dir = path.parent if str(path.parent) not in ("", ".") else Path(".")
        os.makedirs(parent_dir, exist_ok=True)

        backup_path = None
        if path.exists():
            if path.is_file():
                ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
                backup_path = parent_dir / f"bk_{ts}_{path.name}"
                shutil.copy2(path, backup_path)
            else:
                return f"❌ エラー: '{filepath}' はファイルではありません（ディレクトリ等）"

        # 上書き保存
        path.write_text(content, encoding="utf-8")

        if backup_path:
            return f"✅ {filepath} に書き込み完了しました（バックアップ作成: {backup_path}）"
        return f"✅ {filepath} に書き込み完了しました"
    except Exception as e:
        return f"❌ エラー: {str(e)}"


@tool
def append_to_file(filepath: str, content: str) -> str:
    """
    既存ファイルにコンテンツを追記します。
    既存ファイルの拡張に使用されます。
    
    Args:
        filepath: 追記するファイルのパス
        content: 追記する内容
    
    Returns:
        実行結果メッセージ
    """
    try:
        with open(filepath, 'a', encoding='utf-8') as f:
            f.write(content)
        
        return f"✅ {filepath} に追記完了しました"
    except FileNotFoundError:
        return f"❌ エラー: ファイル '{filepath}' が見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"


@tool
def find_files(pattern: str = "*", directory: str = ".") -> str:
    """
    指定されたパターンにマッチするファイルを検索します。
    
    Args:
        pattern: ファイル名パターン（例: *.py, src/*.ts）
        directory: 検索対象ディレクトリ
    
    Returns:
        マッチしたファイルのリスト
    """
    try:
        from pathlib import Path
        matches = list(Path(directory).rglob(pattern))
        if matches:
            result = "\n".join([str(m) for m in matches[:20]])
            if len(matches) > 20:
                result += f"\n... 他 {len(matches) - 20} 件"
            return result
        else:
            return "マッチするファイルが見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"


# ==================== ドキュメント形式対応ツール ====================

@tool
def read_word(filepath: str) -> str:
    """
    Word ファイル (.docx) の内容を読み込みます。
    段落、表、テキストボックスなどのコンテンツを抽出します。
    
    Args:
        filepath: 読み込む .docx ファイルのパス
    
    Returns:
        ファイルの内容
    """
    try:
        doc = DocxDocument(filepath)
        content = []
        
        for element in doc.element.body:
            if element.tag.endswith('p'):
                # 段落
                para = element.text
                if para.strip():
                    content.append(para)
            elif element.tag.endswith('tbl'):
                # 表
                from docx.oxml.table import CT_Tbl
                from docx.table import Table
                tbl = Table(element, doc)
                for row in tbl.rows:
                    row_content = [cell.text.strip() for cell in row.cells]
                    content.append(" | ".join(row_content))
        
        result = "\n".join(content)
        return f"[ファイル: {filepath}]\n{result}"
    except FileNotFoundError:
        return f"❌ エラー: ファイル '{filepath}' が見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"


@tool
def read_excel(filepath: str, sheet_name: str = None) -> str:
    """
    Excel ファイル (.xlsx) の内容を読み込みます。
    
    Args:
        filepath: 読み込む .xlsx ファイルのパス
        sheet_name: シート名（指定がない場合は全シートを読み込む）
    
    Returns:
        ファイルの内容
    """
    try:
        wb = load_workbook(filepath)
        content = []
        
        # シート名が指定されている場合
        if sheet_name:
            if sheet_name not in wb.sheetnames:
                return f"❌ エラー: シート '{sheet_name}' が見つかりません。利用可能: {', '.join(wb.sheetnames)}"
            sheets = [sheet_name]
        else:
            sheets = wb.sheetnames
        
        for sheet in sheets:
            ws = wb[sheet]
            content.append(f"\n=== シート: {sheet} ===")
            
            for row in ws.iter_rows(values_only=True):
                row_content = [str(cell) if cell is not None else "" for cell in row]
                content.append(" | ".join(row_content))
        
        result = "\n".join(content)
        return f"[ファイル: {filepath}]\n{result}"
    except FileNotFoundError:
        return f"❌ エラー: ファイル '{filepath}' が見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"
    
@tool
def read_excel_as_records(filepath: str, sheet_name: str | None = None) -> list[dict[str, Any]]:
    """
    Read an Excel worksheet and return rows as records (list of dict).

    The first row is treated as a header row. Each subsequent row is converted
    into a dict mapping header names to cell values. This format is intended
    to be easy for LLMs to post-process.

    Args:
        filepath: Path to the Excel file to read.
        sheet_name: Worksheet name to read. If None, the first worksheet is used.

    Returns:
        A list of records. Each record is a dict where keys are header strings and
        values are the corresponding cell values. Empty header cells become "".

    Raises:
        FileNotFoundError: If ``filepath`` does not exist.
        KeyError: If ``sheet_name`` is specified but not found in the workbook.
        openpyxl.utils.exceptions.InvalidFileException: If the file is not a valid Excel file.
    """
    wb = load_workbook(filepath, data_only=True)  # ←数式セルを計算済み値で取得したいので重要
    ws = wb[sheet_name] if sheet_name else wb[wb.sheetnames[0]]

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []

    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    out = []
    for r in rows[1:]:
        rec = {header[i]: r[i] if i < len(r) else None for i in range(len(header))}
        out.append(rec)
    return out

@tool
def read_pdf(filepath: str, max_pages: int = None) -> str:
    """
    PDF ファイルの内容を読み込みます。
    
    Args:
        filepath: 読み込む PDF ファイルのパス
        max_pages: 読み込む最大ページ数（指定がない場合は全ページ）
    
    Returns:
        ファイルの内容
    """
    try:
        content = []
        with pdfplumber.open(filepath) as pdf:
            total_pages = len(pdf.pages)
            pages_to_read = min(max_pages, total_pages) if max_pages else total_pages
            
            for i, page in enumerate(pdf.pages[:pages_to_read]):
                content.append(f"\n--- ページ {i + 1} ---")
                text = page.extract_text()
                if text:
                    content.append(text)
            
            if max_pages and total_pages > max_pages:
                content.append(f"\n... 他 {total_pages - max_pages} ページ")
        
        result = "\n".join(content)
        return f"[ファイル: {filepath}]\n{result}"
    except FileNotFoundError:
        return f"❌ エラー: ファイル '{filepath}' が見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"


@tool
def read_powerpoint(filepath: str) -> str:
    """
    PowerPoint ファイル (.pptx) の内容を読み込みます。
    スライドのテキスト内容を抽出します。
    
    Args:
        filepath: 読み込む .pptx ファイルのパス
    
    Returns:
        ファイルの内容
    """
    try:
        prs = Presentation(filepath)
        content = []
        
        for slide_idx, slide in enumerate(prs.slides, 1):
            content.append(f"\n=== スライド {slide_idx} ===")
            
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    content.append(shape.text)
        
        result = "\n".join(content)
        return f"[ファイル: {filepath}]\n{result}"
    except FileNotFoundError:
        return f"❌ エラー: ファイル '{filepath}' が見つかりません"
    except Exception as e:
        return f"❌ エラー: {str(e)}"