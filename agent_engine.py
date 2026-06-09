import os
import subprocess
import re
import sys
import time

from langchain_community.chat_models import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# 1. Initialize local DeepSeek-Coder model via modern ChatOllama interface
llm = ChatOllama(model="deepseek-coder:6.7b", temperature=0.0)

# 2. UNIVERSAL SYSTEM PROMPT: Teaches the LLM to choose the best strategy for any site structure
coder_prompt = ChatPromptTemplate.from_messages([
    ("system", (
        "You are an isolated, production-grade Python automation engine. Output ONLY valid, executable Python code blocks.\n"
        "Do NOT include conversational chatter, greetings, descriptions, or markdown introductions.\n"
        "If you write introductory text, the compiler will crash.\n\n"
        "UNIVERSAL SCRAPING FRAMEWORK CONTRACT:\n"
        "1. Write a complete function named `scrape_data()` that performs the requested task.\n"
        "2. The function `scrape_data()` MUST return a standard Python list of dictionaries containing the parsed fields.\n"
        "3. Import all necessary modules (like requests, bs4, json, re) inside your code script layout.\n"
        "4. CHOOSE THE RIGHT STRATEGY FOR THE TARGET SITE:\n"
        # "   - STRATEGY A (Static/Tabular Data like TIOBE Index): Use `requests` and `BeautifulSoup`. Loop over table rows (`<tr>`) and cells (`<td>`), cleanly parsing the text values.\n"
        "   - STRATEGY B (Dynamic/News Data like Google News or Single Page Apps): Use `playwright.sync_api` to launch a headless browser instance. Wait for elements to load, then pull structural content from semantic tags like `<article>`, `<h3>`, or `<a>` landmarks. Avoid unstable random class names.\n"
        "5. SAFE NUMERIC EXTRACTION RULE: When converting any text or percentage field into a float, ALWAYS clean it first using regex to remove text or trailing letters. Example: float(re.sub(r'[^0-9.]', '', text_variable))\n"
        "6. Do NOT execute or call the function yourself. Just declare the function block."
    )),
    ("user", (
        "TASK: {user_task}\n\n"
        "PREVIOUS COMPILER ATTEMPT:\n{previous_code}\n\n"
        "STACK TRACE RUNTIME ERROR CAUGHT:\n{error_feedback}\n\n"
        "Output ONLY the raw corrected Python code file:"
    ))
])

code_chain = coder_prompt | llm | StrOutputParser()

def auto_install_package(package_name: str) -> tuple[bool, str]:
    """Dynamically installs missing dependencies locally using subprocess."""
    try:
        pkg_map = {"bs4": "beautifulsoup4", "yaml": "pyyaml", "playwright": "playwright", "cloudscraper": "cloudscraper"}
        target_pkg = pkg_map.get(package_name.lower(), package_name)
        
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", target_pkg],
            capture_output=True, text=True, timeout=60
        )
        
        # If installing Playwright, we must also install its browser binaries
        if result.returncode == 0 and target_pkg == "playwright":
            subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], capture_output=True, text=True, timeout=120)
            
        return (True, f"Installed {target_pkg}") if result.returncode == 0 else (False, result.stderr)
    except Exception as e:
        return False, str(e)

def clean_llm_output(raw_output: str) -> str:
    """Isolates raw code blocks cleanly using strong regex structures."""
    cleaned = raw_output.strip()
    
    code_block_match = re.search(r"```python(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if code_block_match:
        return code_block_match.group(1).strip()
        
    generic_block_match = re.search(r"```(.*?)```", cleaned, re.DOTALL)
    if generic_block_match:
        return generic_block_match.group(1).strip()
        
    lines = cleaned.splitlines()
    for idx, line in enumerate(lines):
        if line.startswith("import ") or line.startswith("from ") or line.startswith("def "):
            return "\n".join(lines[idx:]).strip()
            
    return cleaned

def check_for_missing_module(error_message: str) -> str | None:
    """Detects missing library errors inside traceback logs."""
    match = re.search(r"ModuleNotFoundError:\s*No\s*module\s*named\s*'([^']+)'", error_message)
    return match.group(1) if match else None

def execute_python_code(code_content: str):
    """Wraps code, sets up a desktop user-agent proxy harness, and streams output blocks safely."""
    filename = "temp_agent_workspace.py"
    
    harness = (
        "\n\n"
        "if __name__ == '__main__':\n"
        "    import json\n"
        "    import sys\n"
        "    try:\n"
        "        try:\n"
        "            import requests\n"
        "            _orig_get = requests.get\n"
        "            def smart_get(url, *args, **kwargs):\n"
        "                kwargs.setdefault('headers', {\n"
        "                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',\n"
        "                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',\n"
        "                    'Accept-Language': 'en-US,en;q=0.5'\n"
        "                })\n"
        "                kwargs.setdefault('timeout', 15)\n"
        "                return _orig_get(url, *args, **kwargs)\n"
        "            requests.get = smart_get\n"
        "        except ImportError:\n"
        "            pass\n\n"
        "        extracted_dataset = scrape_data()\n"
        "        if not extracted_dataset:\n"
        "            raise ValueError('The scrape_data() function returned an empty list or None target payload.')\n"
        "        print('===DATA_START===')\n"
        "        print(json.dumps(extracted_dataset, indent=2))\n"
        "        print('===DATA_END===')\n"
        "    except Exception as harness_err:\n"
        "        print(f'Runtime Inner Execution Failure: {str(harness_err)}', file=sys.stderr)\n"
        "        sys.exit(1)\n"
    )
    
    with open(filename, "w", encoding="utf-8") as f:
        f.write(code_content + harness)
        
    try:
        process = subprocess.Popen(
            [sys.executable, "-u", filename],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        
        full_stdout = ""
        start_time = time.time()
        timeout_limit = 45
        
        while True:
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
            if line:
                full_stdout += line
                yield {"type": "log", "content": line}
            
            if (time.time() - start_time) > timeout_limit:
                process.kill()
                yield {"type": "log", "content": "\n⚠️ Process forcefully killed due to execution timeout.\n"}
                break
                
        try:
            stdout_rem, stderr_output = process.communicate(timeout=5)
            full_stdout += stdout_rem
        except subprocess.TimeoutExpired:
            process.kill()
            stdout_rem, stderr_output = process.communicate()
            full_stdout += stdout_rem
            
        if process.returncode == 0:
            yield {"type": "final", "success": True, "output": full_stdout}
        else:
            combined_err = stderr_output if stderr_output.strip() else full_stdout
            yield {"type": "final", "success": False, "output": combined_err}
            
    except Exception as e:
        yield {"type": "final", "success": False, "output": f"OS process break: {str(e)}"}
    finally:
        if os.path.exists(filename):
            try:
                os.remove(filename)
            except Exception:
                pass
