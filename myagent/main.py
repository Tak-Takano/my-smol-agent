import os
import sys
import argparse
from pathlib import Path
from dotenv import load_dotenv
from smolagents import CodeAgent, OpenAIModel, WebSearchTool
from myagent.utils import file_utils

# .env から APIキーを読み込む
load_dotenv()

# ==================== モデル設定 ====================

# サポートするモデルリスト
SUPPORTED_MODELS = ['gpt-5', 'gpt-5-mini', 'gpt-5-nano']
DEFAULT_MODEL = 'gpt-5-nano'

def create_agent(model_id: str):
    """指定されたモデルIDでエージェントを作成"""
    # バリデーション
    if model_id not in SUPPORTED_MODELS:
        raise ValueError(
            f"無効なモデルID: {model_id}\n"
            f"サポートされているモデル: {', '.join(SUPPORTED_MODELS)}"
        )
    
    # モデルの初期化
    model = OpenAIModel(
        model_id=model_id,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # エージェントの作成（ファイルシステム操作ツール付き）
    agent = CodeAgent(
        tools=[WebSearchTool(),
                file_utils.list_directory,
                file_utils.read_file,
                file_utils.write_file,
                file_utils.append_to_file,
                file_utils.find_files,
                file_utils.read_word,
                file_utils.read_excel,
                file_utils.read_excel_as_records,
                file_utils.read_pdf,
                file_utils.read_powerpoint
            ],
        model=model,
        add_base_tools=True
    )
    
    return agent

# ==================== CLI / 実行 ====================

def load_task_from_file(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"task file not found: {path}")
    return p.read_text(encoding="utf-8")


def build_task(user_text: str, root: str = ".") -> str:
    """
    ユーザー入力を、エージェントが実行しやすい task 文章に整形します。
    """
    return f"""あなたはローカルフォルダを操作できるエージェントです。
作業対象ルート: {root}

ユーザー要求:
{user_text}

重要（この環境の制約・運用ルール）:
- あなたは「成果物（ファイル）を生成する」ことが目的です。Pythonコードを実行して検証しないでください。
  - 禁止: import テスト、生成したスクリプトの実行、pip/poetry/conda 等でのインストール、サンドボックス内での任意コード実行
- フォルダ操作やファイル読み書きは、必ず提供ツールで行ってください（OS操作や open() 直叩きはしない）。
- 追加依存が必要な場合は、requirements.txt を勝手に更新しないでください。
  - 代わりに「必要な依存」と「想定バージョン」を回答内コメントや別途提案として示してください。

進め方（推奨手順）:
- 日時の指定（今日/何月何日 等）がある場合は、最初に今日の日付を確認する
- まず list_directory("{root}") で構造を把握する
- 対象ファイルを find_files で特定し、必要に応じて read_file で読む
  - Wordなら read_word、Excelなら read_excel、PDFなら read_pdf、PowerPointなら read_powerpoint を使う
- Web検索の指示があったら WebSearchTool で検索する
- 生成物は指示があれば write_file で保存する
  - 既存ファイルを上書きする場合は、上書き前にバックアップを作る（このプロジェクトの write_file はバックアップ付き）
"""

def parse_args(argv):
    parser = argparse.ArgumentParser(description="Folder agent runner")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-p", "--prompt", type=str, help="直接タスク文章を指定")
    group.add_argument("-f", "--file", type=str, help="タスク文章が書かれたファイルパスを指定（utf-8）")
    parser.add_argument("--root", type=str, default=".", help="作業対象ディレクトリ（デフォルト: .）")
    parser.add_argument(
        "-m",
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        choices=SUPPORTED_MODELS,
        help=f"使用するモデル（デフォルト: {DEFAULT_MODEL}）。"
             f"選択可能: {', '.join(SUPPORTED_MODELS)}"
    )
    return parser.parse_args(argv)


def cli():
    """コマンドラインエントリーポイント"""
    args = parse_args(sys.argv[1:])

    # エージェントをモデル指定で作成
    agent = create_agent(args.model)

    # task ソース決定（--file 優先等をしたい場合は mutually_exclusive を外して制御）
    if args.file:
        user_text = load_task_from_file(args.file)
    else:
        user_text = args.prompt

    # root を cwd にする（エージェントの相対パス基準を揃える）
    os.chdir(args.root)

    task = build_task(user_text=user_text, root=".")
    result = agent.run(task)

    print("\n" + "=" * 60)
    print("エージェント実行結果:")
    print("=" * 60)
    print(result)


if __name__ == "__main__":
    cli()
