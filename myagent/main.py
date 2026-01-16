import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import traceback
from myagent.utils.common import parse_args, send, edit, chat, command
from myagent.utils.constants import config

# .env から APIキーを読み込む
load_dotenv()

def cli():
    parse_args()
    
    while True:
        try:
            match config.mode:
                case "one":
                    send()
                    break
                case "command":
                    command()
                case "chat":
                    chat()
                case "edit":
                    edit()
                case "send":
                    send()
                case "end":
                    break
                case other:
                    print(f"Invalid mode {config.mode}")
                    print("goto command")
                    config.mode = 'command'

        except KeyboardInterrupt as e:
            print(f"Key board exit")
            ret = input('Are you sure you want to exit? [y/n]')
            if ret.lower() == 'y':
                break
            else:
                config.mode = 'command'
        except Exception as e:
            print(f"予期せぬエラーが発生しました\n\n{e}\n{traceback.format_exc()}\n\n終了します")
            break

if __name__ == "__main__":
    cli()
