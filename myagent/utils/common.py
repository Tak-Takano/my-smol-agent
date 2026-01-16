
from smolagents import CodeAgent, OpenAIModel, WebSearchTool
from myagent.utils import agent_tools
import argparse
from pathlib import Path
import questionary
import os
import sys
from myagent.utils.constants import SUPPORTED_MODELS, DEFAULT_MODEL, config, custom_style
from myagent.utils.utils import clear_screen, yellow_input, yellow_print, blue_input, blue_print, red_input, red_print,multi_input,call_directory_dialog, get_version,select_model_procedure
import pprint


_agent_cache = {}

def create_agent(model_id: str):
    global _agent_cache
    """指定されたモデルIDでエージェントを作成"""
    # バリデーション
    if model_id not in SUPPORTED_MODELS:
        raise ValueError(
            f"無効なモデルID: {model_id}\n"
            f"サポートされているモデル: {', '.join(SUPPORTED_MODELS)}"
        )
    
    if model_id in _agent_cache.keys():
        return _agent_cache[model_id]
    
    # モデルの初期化
    model = OpenAIModel(
        model_id=model_id,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # エージェントの作成（ファイルシステム操作ツール付き）
    agent = CodeAgent(
        tools=[WebSearchTool(),
                agent_tools.list_directory,
                agent_tools.read_file,
                agent_tools.write_file,
                agent_tools.append_to_file,
                agent_tools.find_files,
                agent_tools.read_word,
                agent_tools.read_excel,
                agent_tools.read_excel_as_records,
                agent_tools.read_pdf,
                agent_tools.read_powerpoint
            ],
        model=model,
        add_base_tools=True
    )

    _agent_cache[model_id] = agent
    
    return agent


def build_task() -> str:
    """
    ユーザー入力を、エージェントが実行しやすい task 文章に整形します。
    """
    user_text = config.prompt
    root = str(config.directory)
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

def parse_args():
    argv = sys.argv[1:]
    parser = argparse.ArgumentParser(description="Folder agent runner")
    group = parser.add_mutually_exclusive_group(required=False)
    group.add_argument("-p", "--prompt", type=str, help="Set prompt directly")
    group.add_argument("-f", "--file", type=str, help="Specify the instruction file (encode=utf-8)")
    parser.add_argument("--root", type=str, default=".", help="Specify the working directory(Default: .)")
    parser.add_argument(
        "-m",
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        choices=SUPPORTED_MODELS,
        help=f"使用するモデル（デフォルト: {DEFAULT_MODEL}）。"
             f"選択可能: {', '.join(SUPPORTED_MODELS)}"
    )

    args = parser.parse_args(argv)

    flg_interactive = False

    if args.prompt is None and args.file is None:
        flg_interactive = True

    tmp_config = {}
    tmp_config['model'] = args.model
    tmp_config['directory'] = Path(args.root).resolve()
    tmp_config['mode'] = "command" if flg_interactive else "one"
    tmp_config['prompt'] = args.prompt if args.prompt else load_task_from_file(args.file) if args.file else ""

    config.update_from_dict(tmp_config)

def load_task_from_file(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"task file not found: {path}")
    return p.read_text(encoding="utf-8")

def edit():
    msg = multi_input("")
    
    if msg is None:
        config.mode = "command"
        return

    if msg.replace('\n', '') =='':
        config.mode = "command"
    else:
        yellow_print(msg)
        config.prompt = msg
        config.mode = "send"


def chat():
    global _agent_cache
    msg = yellow_input("(chat)> ")
    if msg.replace(":","").replace(";","").strip().lower() in ["q",'exit','quit','command']:
        config.mode = "command"

    elif msg.replace(":","").replace(";","").strip().lower() in ['edit']:
        config.mode = "edit"

    elif msg.replace(":","").replace(";","").strip().lower() == "cls":
        clear_screen()
        config.mode = "chat"

    elif msg.replace(":","").replace(";","").strip().lower() == "clear":
        _agent_cache = {}
        config.mode = "chat"

    elif msg =='':
        config.mode = "command"

    else:
        config.prompt = msg
        config.mode = "send"


def send():
    agent = create_agent(config.model)
    task = build_task()
    result = agent.run(task)
    print("\n" + "=" * 60)
    print("エージェント実行結果:")
    print("=" * 60)
    print(result)
    config.mode = "chat"


def command():
    global _agent_cache
    command_list = ["ls","cd","edit","chat","recall","clear","cls","q","end","exit","quit","show model","show env","show version","set model"]
    msg = questionary.autocomplete("(command)$ ", choices=command_list, style=custom_style).ask()
    
    if " " in msg:
        cmds = msg.split(" ")
    else:
        cmds = [msg]
    
    match cmds[0]:
        
        case "ls":
            entries = os.listdir(config.directory)
            files = []
            dirs = []
            for entry in entries:
                if os.path.isfile(entry):
                    files.append(entry)
                elif os.path.isdir(entry):
                    dirs.append(entry)
            
            print("Directories:")
            for d in dirs:
                print(f'\t{d}')
            
            print("Files:",)
            for f in files:
                print(f'\t{f}')
            
            config.mode = 'command'
            return

        case "cd":
            path_to_change = ""
            if len(cmds) == 1:
                path_to_change = call_directory_dialog()
                if not path_to_change: # In the case of cancellation or error
                    config.mode = 'command'
                    return
            else:
                path_to_change = " ".join(cmds[1:])
            
            try:
                os.chdir(path_to_change)
            except FileNotFoundError:
                red_print(f"Error: Path not found: {path_to_change}")
            except NotADirectoryError:
                red_print(f"Error: Not a directory: {path_to_change}")
            except PermissionError:
                red_print(f"Error: Premission denied: {path_to_change}")
            except Exception as e:
                red_print(f"An unexpected error occurred: {e}")

            config.mode = 'command'
            return

        case "edit":
            config.mode = 'edit'
            return

        case "chat":
            config.mode = 'chat'
            return
        
        case "recall":
            config.mode = "send"
            return
        
        case "clear":
            _agent_cache = {}
            config.mode = 'command'
            return
        
        case "cls":
            clear_screen()
            config.mode = 'command'
            return
        
        case "q" | 'end' | 'exit' | 'quit':
            config.mode = "end"
            return
        
        case "show":
            if len(cmds) < 2:
                red_print(f'Invalid comamnd {msg}. Type "help" for command list')
                config.mode = "command"
                return
            
            match cmds[1]:
                case "model":
                    pprint.pprint(SUPPORTED_MODELS)
                case 'env':
                    print(config)
                case 'version':
                    print(get_version())
                case other:
                    red_print(f'Invalid comamnd {msg}. Type "help" for command list')

            config.mode = "command"
            return


        case "set":
            if len(cmds) < 3:
                if cmds[1] == 'model':
                    select_model_procedure()
                else:
                    red_print(f'Invalid comamnd {msg}. Type "help" for command list')
                    config.mode = "command"
                return
            
            match cmds[1]:
                case "model":
                    select_model_procedure(includings=cmds[2:])

                case other:
                    red_print(f'Invalid comamnd {msg}. Type "help" for command list')
                
            config.mode = "command"
            return
            
        case other:
            red_print(f'Invalid comamnd {msg}. Type "help" for command list')
            config.mode = "command"
            return  