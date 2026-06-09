import streamlit as st
import pandas as pd
import json
import io
import re
import time
import plotly.express as px
from agent_engine import code_chain, clean_llm_output, execute_python_code, check_for_missing_module, auto_install_package

st.set_page_config(page_title="Self-Healing Code Engine", page_icon="📊", layout="wide")

# PROFESSIONAL LIGHT THEME CSS: Clean whites, subtle slate grays, and crisp green/blue accents
st.markdown("""
    <style>
    .main { background-color: #f6f8fa; color: #24292f; }
    .stTextArea textarea { background-color: #ffffff !important; color: #24292f !important; border: 1px solid #d0d7de !important; border-radius: 6px !important; }
    .stButton>button { border-radius: 6px; font-weight: 600; padding: 0.5rem 1rem; border: 1px solid transparent; transition: background-color 0.2s; }
    
    /* Action Primary Button (Green) */
    div.stButton > button:first-child { background-color: #2da043; color: white; width: 100%; }
    div.stButton > button:first-child:hover { background-color: #2c974b; }
    
    /* Secondary Clear Button (Slate / White) */
    div.stSidebar div.stButton > button { background-color: #ffffff; color: #24292f; border: 1px solid #d0d7de; width: 100%; }
    div.stSidebar div.stButton > button:hover { background-color: #f3f4f6; border-color: #fd6262; color: #fd6262; }
    
    /* Box Panels styling adjustments */
    .log-box { background-color: #f1f5f9; border-left: 4px solid #0969da; padding: 12px; border-radius: 6px; margin: 10px 0; font-family: monospace; color: #1f2328; }
    .err-box { background-color: #ffebe9; border-left: 4px solid #cf222e; padding: 12px; border-radius: 6px; margin: 10px 0; font-family: monospace; color: #8c1515; }
    .success-box { background-color: #dafbe1; border-left: 4px solid #1a7f37; padding: 12px; border-radius: 6px; margin: 10px 0; color: #1a7f37; }
    .stat-container { background-color: #ffffff; padding: 15px; border-radius: 8px; text-align: center; border: 1px solid #d0d7de; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
    .stat-container h2 { margin: 5px 0 0 0; color: #0969da; }
    </style>
""", unsafe_allow_html=True)

st.title("📈 Advanced Analytics & Intelligent Media Visualization Desk")
st.caption("Autonomous self-correcting extraction pipeline with automated charting and thumbnail processing hooks.")

# Initialize the task parameter within the session state framework if empty
if "user_task_input" not in st.session_state:
    st.session_state.user_task_input = ""

# Callback routing routine to instantly drop cache values on clear button click
def reset_interface_canvas():
    st.session_state.user_task_input = ""
    # Force rerun to clear current extraction containers from active view
    if "pipeline_active" in st.session_state:
        del st.session_state.pipeline_active

with st.sidebar:
    st.header("⚙️ Configuration Profile")
    max_retries = st.slider("Max Engine Loops", min_value=1, max_value=10, value=5)
    st.markdown("---")
    
    # Screen clear button explicitly bound to state reset triggers
    st.subheader("🧹 System Maintenance")
    st.button("Clear Canvas & Inputs", on_click=reset_interface_canvas, help="Wipes current output logs, chart frames, and clears the prompt text arena.")
    
    st.markdown("---")
    st.subheader("💡 Visual Trigger Instructions")
    st.write("• **For Charts**: Ask for numerical metrics like 'Price', 'Ratings', 'Count', or 'Share'.")
    st.write("• **For Thumbnails**: Request image parameters like 'Image URL', 'Thumbnail', or 'Icon Link'.")

# Bounding text field data explicitly to session_state key parameters
user_task = st.text_area(
    "Define your target extraction parameters:",
    key="user_task_input",
    placeholder="e.g., Scrape names and values from a website table."
)

def parse_structured_data(terminal_output: str) -> pd.DataFrame | None:
    pattern = r"===DATA_START===\s*(.*?)\s*===DATA_END==="
    match = re.search(pattern, terminal_output, re.DOTALL)
    
    if match:
        data_string = match.group(1).strip()
        try:
            return pd.DataFrame(json.loads(data_string))
        except json.JSONDecodeError:
            try:
                return pd.read_csv(io.StringIO(data_string))
            except Exception:
                return None
    return None

def preprocess_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df_cleaned = df.copy()
    for col in df_cleaned.columns:
        if df_cleaned[col].dtype == 'object':
            sample = df_cleaned[col].dropna().astype(str).str.strip()
            if sample.str.match(r'^[\$\d\.,%+-]+$').all() and not sample.empty:
                df_cleaned[col] = df_cleaned[col].astype(str).str.replace(r'[%\$,]', '', regex=True)
                df_cleaned[col] = pd.to_numeric(df_cleaned[col], errors='coerce')
    return df_cleaned

# Execution pipeline checks task string viability before firing core loops
if st.button("🚀 Run Intelligent Agent Pipeline"):
    if not user_task.strip():
        st.warning("Please provide a descriptive data execution requirement profile.")
    else:
        col_logs, col_code = st.columns(2)
        
        with col_logs:
            st.subheader("📋 System Telemetry Logs")
            status_container = st.empty()
            logs_container = st.container()
            
        with col_code:
            st.subheader("💻 Active Script Evolution")
            code_container = st.empty()

        current_code = ""
        error_feedback = "None. First initialization run."
        execution_successful = False
        final_raw_stdout = ""

        for attempt in range(1, max_retries + 1):
            status_container.warning(f"⏳ Loop {attempt}/{max_retries}: Writing automation routine...")
            
            try:
                response = code_chain.invoke({
                    "user_task": user_task,
                    "previous_code": current_code,
                    "error_feedback": error_feedback
                })
                current_code = clean_llm_output(response)
            except Exception as le:
                with logs_container:
                    st.markdown(f"<div class='err-box'><b>Ollama Connection Interrupted:</b> {str(le)}</div>", unsafe_allow_html=True)
                break

            with code_container:
                st.code(current_code, language="python")

            status_container.warning(f"⚙️ Loop {attempt}/{max_retries}: Running sandbox verification checks...")
            with logs_container:
                st.markdown(f"**💻 Live Console Output (Attempt {attempt}):**")
                live_terminal_box = st.empty()
            
            accumulated_live_logs = ""
            success = False
            terminal_output = ""
            
            # Consume the execution stream generator line-by-line
            for stream_packet in execute_python_code(current_code):
                if stream_packet["type"] == "log":
                    accumulated_live_logs += stream_packet["content"]
                    live_terminal_box.code(accumulated_live_logs, language="text")
                elif stream_packet["type"] == "final":
                    success = stream_packet["success"]
                    terminal_output = stream_packet["output"]

            final_raw_stdout = terminal_output

            if success:
                execution_successful = True
                status_container.success(f"✅ Data pipeline successfully compiled on attempt {attempt}!")
                break
            else:
                with logs_container:
                    st.markdown(f"**❌ Attempt {attempt} failed.** Decoding stack trace layout...")
                
                missing_module = check_for_missing_module(terminal_output)
                if missing_module:
                    with logs_container:
                        st.markdown(f"<div class='log-box'>📦 Dependency missing. Automatically executing: <b>pip install {missing_module}</b></div>", unsafe_allow_html=True)
                    install_success, install_msg = auto_install_package(missing_module)
                    error_feedback = f"Module '{missing_module}' was missing but has been resolved. Rerun original logic sequence." if install_success else terminal_output
                else:
                    with logs_container:
                        last_line = terminal_output.splitlines()[-1] if terminal_output.strip() else 'Syntax/Execution layout breakdown.'
                        st.markdown(f"<div class='err-box'><b>Traceback Caught:</b><br>{last_line}</div>", unsafe_allow_html=True)
                    error_feedback = terminal_output
                
                time.sleep(1)

        if execution_successful:
            st.markdown("---")
            raw_df = parse_structured_data(final_raw_stdout)
            
            if raw_df is not None and not raw_df.empty:
                df = preprocess_dataframe(raw_df)
                
                col_m1, col_m2, col_m3 = st.columns(3)
                with col_m1:
                    st.markdown(f"<div class='stat-container'><small style='color:#8b949e'>TOTAL ENTRIES PARSED</small><h2>{len(df)}</h2></div>", unsafe_allow_html=True)
                with col_m2:
                    st.markdown(f"<div class='stat-container'><small style='color:#8b949e'>COLUMNS EXTRACTED</small><h2>{len(df.columns)}</h2></div>", unsafe_allow_html=True)
                with col_m3:
                    st.markdown(f"<div class='stat-container'><small style='color:#8b949e'>SELF-HEAL CYCLES</small><h2>{attempt}</h2></div>", unsafe_allow_html=True)
                
                st.markdown("<br>", unsafe_allow_html=True)
                st.subheader("📋 Interactive Data Grid Workspace")
                
                column_config = {}
                for col in df.columns:
                    col_lower = col.lower()
                    if any(x in col_lower for x in ["url", "image", "thumbnail", "icon", "link", "src", "logo"]):
                        column_config[col] = st.column_config.ImageColumn(col, help="Extracted media asset resource link")

                st.dataframe(df, column_config=column_config, use_container_width=True)

                # Dynamic Visual Graph Insight Module
                numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
                text_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

                if len(numeric_cols) >= 1 and len(text_cols) >= 1:
                    st.markdown("---")
                    st.subheader("📊 Dynamic Generated Insights Chart")
                    
                    fig = px.bar(
                        df, 
                        x=text_cols[0], 
                        y=numeric_cols[0], 
                        title=f"Distribution of {numeric_cols[0]} by {text_cols[0]}",
                        template="plotly_dark",
                        color=numeric_cols[0]
                    )
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.error("The agent script ran cleanly but output data boundaries were left empty or unstructured.")
