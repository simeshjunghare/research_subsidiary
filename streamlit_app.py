import streamlit as st
import pandas as pd
import time
import threading
from typing import Dict, List, Set
import json
from datetime import datetime
import io
from company_subsidiaries import (
    get_subsidiaries_hierarchy, 
    create_chrome_driver, 
    clear_webdriver_cache,
    print_hierarchy,
    save_hierarchy_to_file
)

# Page configuration
st.set_page_config(
    page_title="Company Subsidiary Research Tool",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .strategy-box {
        background-color: #f0f8ff;
        border: 2px solid #1f77b4;
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
        color: #333333;
    }
    .level-info {
        background-color: #e8f5e8;
        border-left: 4px solid #4CAF50;
        padding: 0.5rem;
        margin: 0.5rem 0;
        color: #2d5a2d;
    }
    .warning-box {
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        border-radius: 5px;
        padding: 1rem;
        margin: 1rem 0;
        color: #856404;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 5px;
        padding: 1rem;
        margin: 1rem 0;
        color: #155724;
    }
    .metric-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 1rem;
        text-align: center;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        color: #333333;
    }
    .hierarchy-item {
        padding: 0.3rem 0;
        margin: 0.2rem 0;
        border-radius: 4px;
        background-color: #f9f9f9;
    }
</style>
""", unsafe_allow_html=True)

def test_chrome_driver():
    """Test Chrome driver setup"""
    try:
        test_driver = create_chrome_driver()
        test_driver.quit()
        return True, "Chrome driver setup successful!"
    except Exception as e:
        return False, f"Chrome driver setup failed: {str(e)}"

def format_hierarchy_for_display(hierarchy: Dict, level: int = 0) -> List[Dict]:
    """Convert hierarchy to a format suitable for display"""
    display_data = []
    
    for company, data in hierarchy.get("subsidiaries", {}).items():
        display_data.append({
            "Company": company,
            "Level": level,
            "Indent": "  " * level + "├── " if level > 0 else "",
            "Has_Subsidiaries": len(data.get("subsidiaries", {})) > 0
        })
        
        # Recursively add subsidiaries
        if data.get("subsidiaries"):
            child_data = format_hierarchy_for_display(data, level + 1)
            display_data.extend(child_data)
    
    return display_data

def create_download_content(hierarchy: Dict) -> str:
    """Create downloadable content from hierarchy"""
    content = []
    content.append(f"SUBSIDIARY HIERARCHY FOR: {hierarchy['company']}")
    content.append(f"Total companies found: {hierarchy['total_companies_found']}")
    content.append(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    content.append("="*60)
    content.append("")
    
    def add_level(data, indent=0):
        prefix = "  " * indent
        for company, info in data.get("subsidiaries", {}).items():
            content.append(f"{prefix}├── {company}")
            if info.get("subsidiaries"):
                add_level(info, indent + 1)
    
    add_level(hierarchy)
    return "\n".join(content)

def main():
    # Header
    st.markdown('<div class="main-header">🏢 Company Subsidiary Research Tool</div>', unsafe_allow_html=True)
    
    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Test Chrome driver first
        st.subheader("🔧 Driver Test")
        if st.button("Test Chrome Driver"):
            with st.spinner("Testing Chrome driver..."):
                success, message = test_chrome_driver()
                if success:
                    st.success(message)
                else:
                    st.error(message)
                    st.markdown("""
                    **Troubleshooting:**
                    1. Update Google Chrome
                    2. Run: `pip install --upgrade selenium webdriver-manager`
                    3. Restart your terminal
                    """)
        
        st.divider()
        
        # Search Configuration
        st.subheader("🔍 Search Settings")
        company_name = st.text_input("Company Name", placeholder="e.g., Microsoft Corporation")
        
        col1, col2 = st.columns(2)
        with col1:
            max_depth = st.number_input("Max Depth", min_value=1, max_value=10, value=5)
        with col2:
            level1_delay = st.number_input("Level 1 Delay (s)", min_value=0.5, max_value=10.0, value=3.0, step=0.5)
        
        # Hard-coded max workers for backend
        level1_workers = 2
        
        st.divider()
        
        # Strategy Display
        st.subheader("🚀 Strategy Overview")
        
        st.markdown(f"""
        <div class="strategy-box">
            <div class="level-info">
                <strong>All Levels:</strong> {level1_workers} workers (optimized), {level1_delay}s delay<br>
                <em>Consistent parallel processing across all levels</em>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown("""
        <div class="warning-box">
            <strong>🛡️ Anti-Bot Features:</strong><br>
            • Rotating user agents<br>
            • Randomized delays<br>
            • Separate driver instances<br>
            • Natural traffic patterns
        </div>
        """, unsafe_allow_html=True)
    
    # Main content area
    if not company_name:
        st.info("👈 Please enter a company name in the sidebar to begin")
        return
    
    # Search button and results
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        search_button = st.button("🔍 Start Hierarchical Search", type="primary", use_container_width=True)
    with col2:
        clear_cache_button = st.button("🧹 Clear Cache", use_container_width=True)
    with col3:
        if clear_cache_button:
            with st.spinner("Clearing cache..."):
                clear_webdriver_cache()
                st.success("Cache cleared!")
    
    # Initialize session state
    if 'search_results' not in st.session_state:
        st.session_state.search_results = None
    if 'search_in_progress' not in st.session_state:
        st.session_state.search_in_progress = False
    
    # Search execution
    if search_button and not st.session_state.search_in_progress:
        st.session_state.search_in_progress = True
        
        # Create containers for real-time updates
        status_container = st.container()
        progress_container = st.container()
        results_container = st.container()
        
        with status_container:
            st.markdown("### 🔄 Search Progress")
            progress_bar = st.progress(0)
            status_text = st.empty()
            
        with progress_container:
            st.markdown("### 📊 Live Metrics")
            metrics_cols = st.columns(4)
            
            with metrics_cols[0]:
                companies_found = st.metric("Companies Found", "0")
            with metrics_cols[1]:
                current_level = st.metric("Current Level", "1")
            with metrics_cols[2]:
                active_workers = st.metric("Active Workers", level1_workers)
            with metrics_cols[3]:
                elapsed_time = st.metric("Elapsed Time", "0s")
        
        # Start search
        start_time = time.time()
        
        try:
            # Initialize live metrics
            status_text.text("🔍 Starting hierarchical search...")
            progress_bar.progress(10)
            
            # Update initial metrics
            companies_found.metric("Companies Found", "0", "Starting search...")
            current_level.metric("Current Level", "1", "Initializing...")
            active_workers.metric("Active Workers", str(level1_workers), "Ready")
            elapsed_time.metric("Elapsed Time", "0s", "Search started")
            
            # Simulate progress updates during search
            for i in range(20, 80, 20):
                progress_bar.progress(i)
                elapsed = time.time() - start_time
                elapsed_time.metric("Elapsed Time", f"{elapsed:.1f}s", "Searching...")
                status_text.text(f"🔍 Searching level {i//20}... ({elapsed:.1f}s elapsed)")
                time.sleep(0.1)  # Small delay to show progress
            
            # Run the search
            hierarchy = get_subsidiaries_hierarchy(
                company_name=company_name,
                max_depth=max_depth,
                delay_between_searches=level1_delay,
                max_workers=level1_workers
            )
            
            # Update progress
            progress_bar.progress(100)
            elapsed = time.time() - start_time
            status_text.text(f"✅ Search completed in {elapsed:.1f} seconds!")
            
            # Update final metrics
            companies_found.metric("Companies Found", str(hierarchy['total_companies_found']), "Search complete")
            current_level.metric("Current Level", str(max_depth), "Max depth reached")
            active_workers.metric("Active Workers", "0", "Search finished")
            elapsed_time.metric("Elapsed Time", f"{elapsed:.1f}s", "Total time")
            
            # Store results
            st.session_state.search_results = hierarchy
            st.session_state.search_in_progress = False
                
        except Exception as e:
            st.error(f"Search failed: {str(e)}")
            st.session_state.search_in_progress = False
            return
    
    # Display results
    if st.session_state.search_results:
        hierarchy = st.session_state.search_results
        
        st.markdown("---")
        st.markdown("### 📈 Search Results")
        
        # Summary metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown(f"""
            <div class="metric-card">
                <h3 style="color: #1f77b4; margin: 0;">{hierarchy['total_companies_found']}</h3>
                <p style="color: #666; margin: 0.5rem 0 0 0;">Total Companies</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            levels_found = max_depth if hierarchy['total_companies_found'] > 0 else 0
            st.markdown(f"""
            <div class="metric-card">
                <h3 style="color: #ff7f0e; margin: 0;">{levels_found}</h3>
                <p style="color: #666; margin: 0.5rem 0 0 0;">Levels Searched</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"""
            <div class="metric-card">
                <h3 style="color: #2ca02c; margin: 0;">{level1_workers}</h3>
                <p style="color: #666; margin: 0.5rem 0 0 0;">Workers Used</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            efficiency = hierarchy['total_companies_found'] / max(1, max_depth)
            st.markdown(f"""
            <div class="metric-card">
                <h3 style="color: #d62728; margin: 0;">{efficiency:.1f}</h3>
                <p style="color: #666; margin: 0.5rem 0 0 0;">Avg per Level</p>
            </div>
            """, unsafe_allow_html=True)
        
        # Tabs for different views
        tab1, tab2, tab3 = st.tabs(["🌳 Hierarchy View", "📊 Table View", "📥 Download"])
        
        with tab1:
            st.markdown("#### Company Hierarchy")
            if hierarchy['total_companies_found'] > 0:
                # Display hierarchy
                display_data = format_hierarchy_for_display(hierarchy)
                
                for item in display_data:
                    level_color = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"][item['Level'] % 5]
                    icon = "🏢" if item['Level'] == 0 else "📁" if item['Has_Subsidiaries'] else "📄"
                    
                    st.markdown(f"""
                    <div class="hierarchy-item" style="margin-left: {item['Level'] * 20}px; color: {level_color}; font-weight: bold;">
                        {icon} {item['Company']}
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No subsidiaries found for this company.")
        
        with tab2:
            st.markdown("#### Detailed Table View")
            if hierarchy['total_companies_found'] > 0:
                display_data = format_hierarchy_for_display(hierarchy)
                df = pd.DataFrame(display_data)
                
                # Add columns for better display
                df['Company_Display'] = df['Indent'] + df['Company']
                df['Status'] = df['Has_Subsidiaries'].apply(lambda x: "Has Subsidiaries" if x else "No Subsidiaries")
                
                # Display table
                st.dataframe(
                    df[['Company_Display', 'Level', 'Status']].rename(columns={
                        'Company_Display': 'Company',
                        'Level': 'Hierarchy Level',
                        'Status': 'Status'
                    }),
                    use_container_width=True
                )
            else:
                st.info("No data to display in table format.")
        
        with tab3:
            st.markdown("#### Download Results")
            
            col1, col2 = st.columns(2)
            
            with col1:
                # Text download
                text_content = create_download_content(hierarchy)
                st.download_button(
                    label="📄 Download as Text",
                    data=text_content,
                    file_name=f"{company_name}_subsidiary_hierarchy.txt",
                    mime="text/plain"
                )
            
            with col2:
                # JSON download
                json_content = json.dumps(hierarchy, indent=2)
                st.download_button(
                    label="📋 Download as JSON",
                    data=json_content,
                    file_name=f"{company_name}_subsidiary_hierarchy.json",
                    mime="application/json"
                )
            
            # Preview
            st.markdown("#### Preview")
            st.text_area("Text Preview", text_content, height=300)
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #666; margin-top: 2rem;">
        <p>🚀 Enhanced with Consistent Parallelism Strategy | 🛡️ Advanced Bot Detection Avoidance</p>
        <p><em>All Levels: Optimized Parallel Processing</em></p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main() 