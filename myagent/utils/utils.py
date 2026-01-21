from myagent.utils.constants import colors, SUPPORTED_MODELS, config, TASK_IDS
from importlib.metadata import version
import os
import subprocess
import questionary
import tempfile
import tkinter as tk
from tkinter import filedialog

def yellow_input(*args, **kwargs):
    print(colors.yellow, end='')
    ret = input(*args, **kwargs)
    print(colors.reset, end='')
    return ret

def blue_input(*args, **kwargs):
    print(colors.lightcyan, end='')
    ret = input(*args, **kwargs)
    print(colors.reset, end='')
    return ret

def red_input(*args, **kwargs):
    print(colors.lightred, end='')
    ret = input(*args, **kwargs)
    print(colors.reset, end='')
    return ret

def red_print(*args, **kwargs): print(colors.lightred, end='');print(*args, **kwargs);print(colors.reset, end='')
def yellow_print(*args, **kwargs): print(colors.yellow, end='');print(*args, **kwargs);print(colors.reset, end='')
def blue_print(*args, **kwargs): print(colors.lightblue, end='');print(*args, **kwargs);print(colors.reset, end='')
def white_print(*args, **kwargs): print(colors.reset, end='');print(*args, **kwargs);print(colors.reset, end='')

def get_version():
    try:
        return version("llmutils")
    except:
        return "unknown" #インストールされていない時
    
def clear_screen():
    # OSに依存した方法でコンソールをクリア
    if os.name == 'nt': # Windowsの場合
        subprocess.call('cls', shell=True)
    else: # MacOS / Linuxの場合
        subprocess.call('clear', shell=True)

def get_models(includings=[''], excludings=['']):
    model_list = SUPPORTED_MODELS #openai_get_modellist() + gemini_get_modellist() + ollama_get_modellist()
    if isinstance(includings, str):
        includings = [includings]
    for including in includings:
        if including != '':
            model_list = [m for m in model_list if including.lower() in m.lower()]

    if isinstance(excludings, str):
        excludings = [excludings]
    for excluding in excludings:
        if excluding !='':
            model_list = [m for m in model_list if excluding.lower() not in m.lower()]
    return model_list

def select_model_procedure(includings=[''], excludings=['']):
    # Get models
    model_list = get_models(includings=includings, excludings=excludings)
    answer = questionary.select("select a model", choices=model_list).ask()
    if answer is not None:
        config.model = answer # model name always is provided as "[distributor] [model name]"
        white_print("Set model to ", config.model)
    else:
        white_print("Cancelled")

def select_tasks():
    # Get models
    model_list = TASK_IDS
    answer = questionary.select("select a task", choices=model_list).ask()
    if answer is not None:
        config.task_id = answer # model name always is provided as "[distributor] [model name]"
        white_print("Set task to ", config.task_id)
    else:
        white_print("Cancelled")

def multi_input(initial_content='', editor_path='notepad.exe'):
    with tempfile.NamedTemporaryFile(delete=False, suffix='.txt') as temp_file:
        temp_file.write(initial_content.encode('utf-8'))
        temp_file.close()

        try:
            subprocess.call([editor_path, temp_file.name])
            with open(temp_file.name, 'r', encoding='utf-8') as file:
                content = file.read()
        except Exception as e:
            red_print(f'Error: {e}')
            config.mode = 'command'
            return None
        finally:
            os.remove(temp_file.name)
    return content

def call_directory_dialog():
    """
    ディレクトリ選択ダイアログを表示し、選択されたディレクトリパスを返す。
    キャンセルされた場合は空文字列を返す。
    """
    try:
        root = tk.Tk()
        root.withdraw()  # Tk のメインウィンドウを表示しない
        # 現在のカレントディレクトリを初期表示ディレクトリとする
        root.attributes('-topmost', True)
        root.update()
        initial_dir = os.getcwd()
        dir_path = filedialog.askdirectory(
            title="Select Directory",
            initialdir=initial_dir
        )
        root.attributes('-topmost', False)
        root.destroy()
        return dir_path  # 選択されたパス or キャンセル時は ""
    except Exception as e:
        red_print(f"An error occurred : {e}")
        return "" # エラー時も空文字列を返す