# pyrefly: ignore [missing-import]
import streamlit as st
import requests
import os

# Set page configuration at the very top
st.set_page_config(
    page_title="Universal Memory AI Chat",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Backend API Configuration
API_BASE_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

# Custom CSS for Premium Glassmorphic / Dark Aesthetics
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');

    /* Font styling overrides */
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', 'Outfit', sans-serif;
    }

    /* Gradient background for the app */
    .stApp {
        background: radial-gradient(circle at top right, #1a1e29, #0e1117 80%);
        color: #f8fafc;
    }

    /* Custom scrollbars */
    ::-webkit-scrollbar {
        width: 6px;
        height: 6px;
    }
    ::-webkit-scrollbar-track {
        background: transparent;
    }
    ::-webkit-scrollbar-thumb {
        background: rgba(255, 255, 255, 0.08);
        border-radius: 10px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: rgba(255, 255, 255, 0.18);
    }

    /* Style the sidebar container */
    [data-testid="stSidebar"] {
        background-color: rgba(13, 17, 23, 0.95) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.08);
    }

    /* Main Area Headers */
    .chat-header {
        font-family: 'Outfit', sans-serif;
        font-size: 2.2rem;
        font-weight: 700;
        background: linear-gradient(135deg, #a5b4fc 0%, #c084fc 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    .chat-subheader {
        font-size: 1rem;
        color: #94a3b8;
        margin-bottom: 2rem;
    }

    /* Sidebar Memory Section Title */
    .sidebar-section-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1.1rem;
        font-weight: 600;
        color: #e2e8f0;
        margin-top: 1.5rem;
        margin-bottom: 0.8rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        padding-bottom: 0.4rem;
    }

    /* Memory visualizer cards */
    .memory-card {
        background: rgba(16, 185, 129, 0.05);
        border: 1px solid rgba(16, 185, 129, 0.15);
        border-left: 4px solid #10b981;
        border-radius: 8px;
        padding: 0.65rem 0.8rem;
        margin-bottom: 0.6rem;
        font-size: 0.88rem;
        color: #cbd5e1;
        line-height: 1.4;
        transition: all 0.25s ease;
        animation: fadeIn 0.4s ease-out;
    }
    .memory-card:hover {
        background: rgba(16, 185, 129, 0.08);
        border-color: rgba(16, 185, 129, 0.3);
        transform: translateX(3px);
    }

    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(5px); }
        to { opacity: 1; transform: translateY(0); }
    }

    /* Adjust Streamlit button paddings and styling */
    .stButton > button {
        border-radius: 8px !important;
        transition: all 0.2s ease !important;
    }

    /* Thread Action Buttons styling (secondary buttons) */
    div[data-testid="stColumn"] button {
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
        background-color: rgba(255, 255, 255, 0.02) !important;
        color: #cbd5e1 !important;
    }
    div[data-testid="stColumn"] button:hover {
        background-color: rgba(255, 255, 255, 0.08) !important;
        border-color: rgba(255, 255, 255, 0.15) !important;
        color: #ffffff !important;
    }

    /* Warning box customization */
    .stAlert {
        border-radius: 10px !important;
        background-color: rgba(30, 41, 59, 0.5) !important;
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
    }
</style>
""", unsafe_allow_html=True)


# ==========================================
# Session State Setup
# ==========================================
if "current_thread_id" not in st.session_state:
    st.session_state.current_thread_id = None
if "renaming_thread_id" not in st.session_state:
    st.session_state.renaming_thread_id = None


# ==========================================
# Helper API calls
# ==========================================

def fetch_threads():
    """Fetches all chat threads from backend."""
    try:
        res = requests.get(f"{API_BASE_URL}/threads")
        if res.status_code == 200:
            return res.json()
        return []
    except Exception:
        return []

def create_new_thread():
    """Calls backend to create a new thread."""
    try:
        res = requests.post(f"{API_BASE_URL}/thread")
        if res.status_code == 201:
            return res.json().get("thread_id")
        else:
            try:
                err_msg = res.json().get("detail", "Unknown backend error")
            except Exception:
                err_msg = res.text
            st.sidebar.error(f"Failed to create thread (Status {res.status_code}): {err_msg}")
    except Exception as e:
        st.sidebar.error(f"Error creating thread: {e}")
    return None

def rename_thread(thread_id: int, new_name: str):
    """Calls backend to rename a thread."""
    try:
        res = requests.put(f"{API_BASE_URL}/thread/{thread_id}", json={"name": new_name})
        if res.status_code == 200:
            return True
        else:
            st.sidebar.error(f"Failed to rename thread: {res.json().get('detail')}")
    except Exception as e:
        st.sidebar.error(f"Error renaming thread: {e}")
    return False

def delete_thread(thread_id: int):
    """Calls backend to delete a thread."""
    try:
        res = requests.delete(f"{API_BASE_URL}/thread/{thread_id}")
        if res.status_code == 200:
            return True
    except Exception as e:
        st.sidebar.error(f"Error deleting thread: {e}")
    return False

def fetch_messages(thread_id: int):
    """Fetches all messages for a thread from backend."""
    try:
        res = requests.get(f"{API_BASE_URL}/{thread_id}/messages" if "thread" in API_BASE_URL else f"{API_BASE_URL}/thread/{thread_id}/messages")
        if res.status_code == 200:
            return res.json()
        return []
    except Exception:
        return []

def fetch_memories():
    """Fetches all global memories from backend."""
    try:
        res = requests.get(f"{API_BASE_URL}/memories")
        if res.status_code == 200:
            return res.json()
        return []
    except Exception:
        return []


# ==========================================
# Sidebar UI (Thread Manager & Memory Visualizer)
# ==========================================

# Test connection to backend
backend_online = True
try:
    # A simple ping or check on threads
    requests.get(f"{API_BASE_URL}/threads", timeout=2)
except Exception:
    backend_online = False

if not backend_online:
    st.error("⚠️ Backend server is offline. Please launch the backend with:")
    st.code("uvicorn app:app --reload", language="bash")
    if st.button("🔄 Retry Connection"):
        st.rerun()
    st.stop()


# Sidebar Header
st.sidebar.markdown("<h2 style='text-align: center; color: #a5b4fc; margin-bottom: 1rem;'>🧠 AI Chat System</h2>", unsafe_allow_html=True)

# New Thread Button (gradient accent styling handled via key button check)
if st.sidebar.button("➕ New Conversation", use_container_width=True, type="primary"):
    new_tid = create_new_thread()
    if new_tid:
        st.session_state.current_thread_id = new_tid
        st.session_state.renaming_thread_id = None
        st.rerun()

st.sidebar.markdown("<div class='sidebar-section-title'>💬 Conversations</div>", unsafe_allow_html=True)

# Fetch all active threads
threads = fetch_threads()

# Select default thread if none active
if threads and st.session_state.current_thread_id is None:
    st.session_state.current_thread_id = threads[0]["id"]

# Thread list rendering
if not threads:
    st.sidebar.info("No conversations yet. Create one above!")
else:
    for t in threads:
        tid = t["id"]
        tname = t["name"]
        is_active = (tid == st.session_state.current_thread_id)

        # Inline Rename layout
        if st.session_state.renaming_thread_id == tid:
            col_ren_input, col_ren_actions = st.sidebar.columns([3, 1.2])
            with col_ren_input:
                new_title = st.text_input(
                    "Rename Input",
                    value=tname,
                    key=f"ren_input_{tid}",
                    label_visibility="collapsed"
                )
            with col_ren_actions:
                col_save, col_cancel = st.columns(2)
                with col_save:
                    if st.button("💾", key=f"save_ren_{tid}", help="Save name"):
                        if new_title.strip():
                            rename_thread(tid, new_title.strip())
                            st.session_state.renaming_thread_id = None
                            st.rerun()
                with col_cancel:
                    if st.button("❌", key=f"cancel_ren_{tid}", help="Cancel"):
                        st.session_state.renaming_thread_id = None
                        st.rerun()
        else:
            # Standard listing layout
            col_btn, col_actions = st.sidebar.columns([3.8, 1.4])
            
            with col_btn:
                # Active vs inactive visual emoji indicators
                btn_lbl = f"💬 {tname}" if is_active else f"📁 {tname}"
                
                # Active thread highlights slightly differently using container helper
                if st.button(
                    btn_lbl, 
                    key=f"thread_select_{tid}", 
                    use_container_width=True,
                ):
                    st.session_state.current_thread_id = tid
                    st.session_state.renaming_thread_id = None
                    st.rerun()
            
            with col_actions:
                col_edit, col_del = st.columns(2)
                with col_edit:
                    if st.button("✏️", key=f"edit_trigger_{tid}", help="Rename thread"):
                        st.session_state.renaming_thread_id = tid
                        st.rerun()
                with col_del:
                    if st.button("🗑️", key=f"del_trigger_{tid}", help="Delete thread"):
                        if delete_thread(tid):
                            if st.session_state.current_thread_id == tid:
                                st.session_state.current_thread_id = None
                            st.rerun()

# Universal Shared Memory visualizer panel
st.sidebar.markdown("<div class='sidebar-section-title'>🧠 Universal Memory (Global)</div>", unsafe_allow_html=True)
st.sidebar.caption("Captured facts shared across all conversations:")

memories = fetch_memories()
if not memories:
    st.sidebar.markdown(
        "<div style='color: #64748b; font-size: 0.85rem; font-style: italic; padding: 0.5rem;'>"
        "No global memories recorded yet.<br><br>"
        "Try saying something like:<br>"
        "<i>'My favorite language is Python'</i> or <i>'I live in Hyderabad'</i>."
        "</div>", 
        unsafe_allow_html=True
    )
else:
    # Scrollable container for global memory items
    for m in memories:
        st.sidebar.markdown(
            f"<div class='memory-card'>💡 {m['content']}</div>",
            unsafe_allow_html=True
        )


# ==========================================
# Main Chat Panel
# ==========================================

# Show a title layout
st.markdown("<h1 class='chat-header'>Universal Memory Chat Assistant</h1>", unsafe_allow_html=True)
st.markdown("<p class='chat-subheader'>A FastAPI + Streamlit application demonstrating multi-thread chat memory sync.</p>", unsafe_allow_html=True)

if st.session_state.current_thread_id is None:
    # Empty State - user has no active thread
    st.markdown("""
    <div style='background-color: rgba(255,255,255,0.02); border: 1px dashed rgba(255,255,255,0.1); border-radius: 12px; padding: 3rem; text-align: center;'>
        <h3 style='color: #a5b4fc; font-weight: 500;'>Welcome to AI Chat!</h3>
        <p style='color: #94a3b8; font-size: 0.95rem; margin-bottom: 1.5rem;'>To get started, please create a new conversation thread using the button in the sidebar.</p>
    </div>
    """, unsafe_allow_html=True)
else:
    # Retrieve current active thread info
    active_thread_name = "Conversation"
    if threads:
        for t in threads:
            if t["id"] == st.session_state.current_thread_id:
                active_thread_name = t["name"]
                break
                
    st.markdown(f"##### Active Thread: `{active_thread_name}`")
    
    # Retrieve history
    chat_messages = fetch_messages(st.session_state.current_thread_id)
    
    # Render chat messages
    for msg in chat_messages:
        role = msg["role"]
        content = msg["content"]
        with st.chat_message(role):
            st.markdown(content)

    # Chat input
    user_input = st.chat_input("Message Llama3-8B...")
    
    if user_input:
        user_input_stripped = user_input.strip()
        if user_input_stripped:
            # 1. Render user message instantly
            with st.chat_message("user"):
                st.markdown(user_input_stripped)
                
            # 2. Query FastAPI Chat Endpoint
            with st.spinner("Llama3 is thinking..."):
                try:
                    payload = {
                        "thread_id": st.session_state.current_thread_id,
                        "message": user_input_stripped
                    }
                    res = requests.post(f"{API_BASE_URL}/chat", json=payload)
                    
                    if res.status_code == 200:
                        # Success - reload to show updated thread messages and memory updates
                        st.rerun()
                    else:
                        err_msg = res.json().get("detail", "Failed to get response.")
                        st.error(f"Backend Error: {err_msg}")
                except Exception as e:
                    st.error(f"Error communicating with backend: {e}")
