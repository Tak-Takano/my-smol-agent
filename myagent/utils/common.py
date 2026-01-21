
from smolagents import CodeAgent, OpenAIModel, WebSearchTool
from myagent.utils import agent_tools
import argparse
from pathlib import Path
import questionary
import os
import sys
from myagent.utils.constants import SUPPORTED_MODELS, DEFAULT_MODEL, TASK_IDS, config, custom_style
from myagent.utils.utils import clear_screen, yellow_input, yellow_print, blue_input, blue_print, red_input, red_print,white_print,multi_input,call_directory_dialog, get_version,select_model_procedure,select_tasks
import pprint
import yaml


_agent_cache = {}

def create_agent(model_id: str, task_id: str, filtered_tools:list):
    global _agent_cache
    """指定されたモデルIDでエージェントを作成"""
    # バリデーション
    if model_id not in SUPPORTED_MODELS:
        raise ValueError(
            f"Invalid model ID: {model_id}\n"
            f"Available models: {', '.join(SUPPORTED_MODELS)}"
        )
    
    if task_id in _agent_cache.keys():
        return _agent_cache[task_id]
    
    # モデルの初期化
    model = OpenAIModel(
        model_id=model_id,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # エージェントの作成（ファイルシステム操作ツール付き）
    agent = CodeAgent(
        tools=filtered_tools,
        model=model,
        add_base_tools=True
    )

    _agent_cache[task_id] = agent
    
    return agent

def get_agent_instruction(task_id):
    """
    YAMLから指示文を生成し、許可されたツールのみをフィルタリングして返す
    """
    parent = Path(__file__).resolve().parent
    with open(parent/"instructions.yaml", 'r', encoding='utf-8') as f:
        instruction = yaml.safe_load(f)

    if task_id not in instruction['tasks']:
        raise ValueError(f"Task ID '{task_id}' not found")

    task_data = instruction['tasks'][task_id]
    common_prompt = instruction['common_system_prompt']
    # --- 1. システムプロンプトの組み立て ---
    full_prompt = f"""
{common_prompt}
ROOT
ユーザー要求:
USER_TEXT

# あなたの目的: {task_data['description']}

# 重要（この環境の制約・運用ルール）:
{task_data['constraints']}

# 進め方（推奨手順）:
{task_data['steps']}
"""
    full_prompt = full_prompt.replace("USER_TEXT", "{user_text}")
    if task_id in ['DOC_TRANS', 'DOC_REPORT', 'CODE_EDIT']:
        full_prompt = full_prompt.replace("ROOT", "作業対象ルート: {root}\n")
    else:
        full_prompt = full_prompt.replace("ROOT", "")

    # --- 2. ツールのフィルタリング ---
    all_tools=[
        agent_tools.list_directory,
        agent_tools.read_file,
        agent_tools.write_file,
        agent_tools.append_to_file,
        agent_tools.find_files,
        agent_tools.read_word,
        agent_tools.read_excel,
        agent_tools.read_excel_as_records,
        agent_tools.read_pdf,
        agent_tools.read_powerpoint,
        WebSearchTool()]
    # tools_allowed が [] の場合は空リスト、そうでなければインデックスで抽出
    allowed_indices = task_data.get('tools_allowed', [])

    # -1 が含まれている場合の考慮（もし修正前のYAMLを使う場合）
    if -1 in allowed_indices:
        filtered_tools = []
    else:
        filtered_tools = [all_tools[i] for i in allowed_indices if i < len(all_tools)]

    return full_prompt.strip(), filtered_tools


def task_routing(prompt) -> str:
    task_id = config.task_id
    # SIMPLE_TRANS, DOC_TRANS, DOC_REPORT, CODE_EDIT, WEB_REPORTのどれかをしていする
    template, filtered_tools = get_agent_instruction(task_id)
    return task_id, template, filtered_tools

def parse_args():
    argv = sys.argv[1:]
    parser = argparse.ArgumentParser(description="Folder agent runner",formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=False)
    group.add_argument("-p", "--prompt", type=str, help="Set prompt directly")
    group.add_argument("-f", "--file", type=str, help="Specify the instruction file (encode=utf-8)")
    parser.add_argument("--root", type=str, default=".", help="Specify the working directory (Default: .)")
    parser.add_argument(
        "-m",
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        choices=SUPPORTED_MODELS,
        help=f"Model to use (Default: {DEFAULT_MODEL})\t"
             f"Available options: {', '.join(SUPPORTED_MODELS)}"
    )
    parser.add_argument(
        "-t",
        "--task",
        type=str,
        default=TASK_IDS[0],
        choices=TASK_IDS,
        help=f"Task to run (Default: {TASK_IDS[0]})\t"
             f"Available options: {', '.join(TASK_IDS)}"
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
    user_text = config.prompt
    root = str(config.directory)
    task_id, template, filtered_tools = task_routing(user_text)
    task =  template.format(user_text=user_text, root=root)
    agent = create_agent(config.model, task_id, filtered_tools)
    result = agent.run(task)

    red_print("\n" + "=" * 60)
    red_print("Agent Run Result:")
    red_print("=" * 60)
    white_print(result)
    config.mode = "chat"


def command():
    global _agent_cache
    command_list = ["ls","cd","edit","chat","recall","clear","cls","q","end","exit","quit","show model","show env","show version","set model","set task"]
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
                elif cmds[1] == 'task':
                    select_tasks()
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