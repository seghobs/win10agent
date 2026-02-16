import os
import subprocess
import time
import shutil
import json
from flask import Flask, render_template, request, Response, stream_with_context
from google import genai
from google.genai import types

app = Flask(__name__)

# --- Configuration ---
from dotenv import load_dotenv

load_dotenv()

# --- Configuration ---
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_ID = os.getenv("MODEL_ID", "gemini-3-pro-preview")

if not API_KEY:
    print("Warning: GEMINI_API_KEY not found in environment variables.")

# --- Global Client & Chat State ---
# (In a real production app, this should be per-session/user)
client = None
chat_session = None

def init_chat():
    global client, chat_session
    if not client:
        try:
            client = genai.Client(api_key=API_KEY)
        except Exception as e:
            print(f"Error initializing client: {e}")
            return False

    if not chat_session:
        tools = [
            list_installed_programs, 
            list_directory, 
            rename_item, 
            get_desktop_path, 
            create_folder, 
            move_file,
            delete_item,
            read_file,
            write_file,
            run_system_command,
            run_admin_command
        ]
        
        chat_session = client.chats.create(
            model=MODEL_ID,
            config=types.GenerateContentConfig(
                tools=tools,
                temperature=0.7,
                system_instruction="""You are an intelligent System Assistant for Windows.
                
                CORE RULES:
                1. Support Turkish and English commands naturally.
                2. Infer user intent even with typos (e.g. "masasütümde" -> "masaüstümde").
                3. EXECUTE commands immediately without asking for confirmation unless destructive.
                4. If the user mentions "desktop" or "masaüstü" or similar, refer to the Desktop directory.
                
                5. File Organization:
                   - To organize files: create_folder -> list_directory -> move_file.
                
                6. Advanced Capabilities:
                   - You can DELETE files/folders (delete_item) - Use caution.
                   - You can READ/WRITE files (read_file, write_file).
                   - You can RUN arbitrary system commands (run_system_command).
                   - **IMPORTANT**: For system changes (install/uninstall, user management, changing settings), use `run_admin_command`.
                     - Example: To rename user: `run_admin_command("wmic useraccount where name='oldname' rename 'newname'")`
                     - Example: To uninstall: `run_admin_command("uninstall string...")`
                
                TOOLS:
                - list_installed_programs: Lists Windows programs.
                - list_directory: Lists contents of a folder. Use path='desktop' for Desktop.
                - rename_item: Renames files/folders.
                - create_folder: Creates a new directory.
                - move_file: Moves a file to a new destination.
                - delete_item: Deletes a file or directory.
                - read_file/write_file: Manipulate file content.
                - run_system_command: Execute standard terminal commands.
                - run_admin_command: Execute commands requiring ADMINISTRATOR privileges (triggers popup).
                """
            )
        )
    return True

# --- Tool Definitions (Keep logic identical to CLI) ---

def resolve_path(path: str, allow_creation: bool = False):
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    # Fix separators
    path = path.replace("/", os.sep).replace("\\", os.sep)
    
    # Handle "desktop" keyword
    if path.lower() == "desktop":
        return desktop
    if path.lower().startswith("desktop" + os.sep):
        path = path[8:]
    
    candidates = [os.path.join(desktop, path), os.path.abspath(path)]
    if not allow_creation:
        for candidate in candidates:
            if os.path.exists(candidate):
                return candidate
    
    if os.path.isabs(path):
        return path
    return os.path.join(desktop, path)

def list_installed_programs():
    try:
        ps_command = r"""
        Get-ItemProperty HKLM:\Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall\* | Select-Object DisplayName, UninstallString | Where-Object { $_.DisplayName } | Sort-Object DisplayName;
        Get-ItemProperty HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\* | Select-Object DisplayName, UninstallString | Where-Object { $_.DisplayName } | Sort-Object DisplayName;
        """
        # Added errors='replace' to prevent crashing on Turkish characters or undefined bytes
        result = subprocess.run(["powershell", "-Command", ps_command], capture_output=True, text=True, errors='replace', check=False)
        if result.returncode != 0: return f"Error: {result.stderr}"
        
        # Parse output manually or just return raw if readable. 
        # PowerShell output with Select-Object is usually formatted. Let's force list format or CSV for easier parsing by LLM.
        # Let's try to get a cleaner text output.
        
        return f"Installed Programs (Command Output):\n{result.stdout[:15000]}" # Increase limit, pass raw output so LLM extracts UninstallString
    except Exception as e: return f"Error: {str(e)}"

def list_directory(path: str = "."):
    try:
        target_path = resolve_path(path)
        if not os.path.exists(target_path): return f"Error: Path '{target_path}' does not exist."
        items = os.listdir(target_path)
        return f"Contents of {target_path}:\n" + "\n".join(items)
    except Exception as e: return f"Error: {str(e)}"

def rename_item(old_path: str, new_name: str):
    try:
        real_old_path = resolve_path(old_path)
        if not os.path.exists(real_old_path): return f"Error: '{real_old_path}' not found."
        directory = os.path.dirname(real_old_path)
        real_new_path = os.path.join(directory, new_name)
        os.rename(real_old_path, real_new_path)
        return f"Renamed to '{new_name}'"
    except Exception as e: return f"Error: {str(e)}"

def create_folder(path: str):
    try:
        target_path = resolve_path(path, allow_creation=True)
        os.makedirs(target_path, exist_ok=True)
        return f"Created folder: {target_path}"
    except Exception as e: return f"Error: {str(e)}"

def move_file(source: str, destination: str):
    try:
        real_source = resolve_path(source)
        real_dest = resolve_path(destination, allow_creation=True)
        shutil.move(real_source, real_dest)
        return f"Moved to '{real_dest}'"
    except Exception as e: return f"Error: {str(e)}"

def delete_item(path: str):
    try:
        target_path = resolve_path(path)
        if not os.path.exists(target_path): return f"Error: '{target_path}' not found."
        if os.path.isdir(target_path): shutil.rmtree(target_path)
        else: os.remove(target_path)
        return f"Successfully deleted: {target_path}"
    except Exception as e: return f"Error: {str(e)}"

def read_file(path: str):
    try:
        target_path = resolve_path(path)
        if not os.path.exists(target_path): return f"Error: '{target_path}' not found."
        # Added errors='replace' to prevent read errors
        with open(target_path, 'r', encoding='utf-8', errors='replace') as f: return f.read()[:5000]
    except Exception as e: return f"Error: {str(e)}"

def write_file(path: str, content: str):
    try:
        target_path = resolve_path(path, allow_creation=True)
        with open(target_path, 'w', encoding='utf-8') as f: f.write(content)
        return f"Successfully wrote to: {target_path}"
    except Exception as e: return f"Error: {str(e)}"

def run_system_command(command: str):
    """Runs a shell command (cmd/powershell)."""
    print(f"DEBUG: Running command: {command}")
    try:
        # Added errors='replace' to prevent crashing on command output
        result = subprocess.run(command, shell=True, capture_output=True, text=True, errors='replace')
        return f"Output:\n{result.stdout}\nErrors:\n{result.stderr}"
    except Exception as e: return f"Error: {str(e)}"

def run_admin_command(command: str):
    """Runs a command as Administrator (triggers UAC prompt)."""
    try:
        # Use PowerShell to run the command with elevation
        # We need to escape quotes carefully
        cmd_escaped = command.replace('"', '`"')
        ps_command = f'Start-Process cmd -ArgumentList "/c {command}" -Verb RunAs -Wait'
        
        print(f"DEBUG: Running Admin Command: {ps_command}")
        result = subprocess.run(["powershell", "-Command", ps_command], capture_output=True, text=True, errors='replace')
        
        if result.returncode == 0:
            return "Command executed with Admin privileges (check the popup window if one appeared, or verify the action)."
        else:
            return f"Error executing as admin: {result.stderr}"
    except Exception as e: return f"Error: {str(e)}"

def get_desktop_path():
    return os.path.join(os.path.expanduser("~"), "Desktop")

# --- Flask Routes ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/stream', methods=['POST'])
def stream():
    user_input = request.json.get('message')
    if not user_input:
        return Response("No input", status=400)
    
    init_chat() # ensure chat is ready

    def generate():
        try:
            # Yield thinking status
            yield f"data: {json.dumps({'type': 'status', 'content': 'Thinking...'})}\n\n"
            
            # Initial API call
            max_retries = 3
            response = None
            for attempt in range(max_retries):
                try:
                    response = chat_session.send_message(user_input)
                    break
                except Exception as api_err:
                    if "429" in str(api_err):
                        yield f"data: {json.dumps({'type': 'status', 'content': f'Rate limit wait ({attempt+1})...'})}\n\n"
                        time.sleep(5)
                    else:
                        raise api_err
            
            if not response:
                yield f"data: {json.dumps({'type': 'error', 'content': 'API Rate limit exhausted'})}\n\n"
                return

            # Tool Loop
            while True:
                if not response.candidates or not response.candidates[0].content.parts:
                    if response.text:
                        yield f"data: {json.dumps({'type': 'final', 'content': response.text})}\n\n"
                    break
                
                part = response.candidates[0].content.parts[0]
                
                if part.function_call:
                    fc = part.function_call
                    fn_name = fc.name
                    fn_args = fc.args
                    
                    # Notify frontend tool is running
                    yield f"data: {json.dumps({'type': 'tool_start', 'tool': fn_name, 'args': fn_args})}\n\n"
                    
                    # Execute tool
                    res = "Error: Unknown tool"
                    try:
                        if fn_name == "list_installed_programs": res = list_installed_programs()
                        elif fn_name == "list_directory": res = list_directory(**fn_args)
                        elif fn_name == "rename_item": res = rename_item(**fn_args)
                        elif fn_name == "get_desktop_path": res = get_desktop_path()
                        elif fn_name == "create_folder": res = create_folder(**fn_args)
                        elif fn_name == "move_file": res = move_file(**fn_args)
                        elif fn_name == "delete_item": res = delete_item(**fn_args)
                        elif fn_name == "read_file": res = read_file(**fn_args)
                        elif fn_name == "write_file": res = write_file(**fn_args)
                        elif fn_name == "run_system_command": res = run_system_command(**fn_args)
                        elif fn_name == "run_admin_command": res = run_admin_command(**fn_args)
                    except Exception as e:
                        res = f"Error: {e}"
                    
                    # Notify frontend tool finished
                    yield f"data: {json.dumps({'type': 'tool_end', 'tool': fn_name, 'result': str(res)})}\n\n"
                    
                    # Send result back
                    for attempt in range(max_retries):
                        try:
                            response = chat_session.send_message(
                                types.Content(parts=[types.Part.from_function_response(name=fn_name, response={"result": res})])
                            )
                            break
                        except Exception as e:
                            if "429" in str(e):
                                time.sleep(5)
                            else:
                                raise e
                else:
                    # Final text response
                    if response.text:
                        yield f"data: {json.dumps({'type': 'final', 'content': response.text})}\n\n"
                    break
                    
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return Response(stream_with_context(generate()), mimetype='text/event-stream')

if __name__ == '__main__':
    app.run(debug=True, port=5000)
