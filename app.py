import streamlit as st
import pandas as pd
import plotly.express as px
import os
import io
from collections import Counter
from azure.identity import DefaultAzureCredential
from azure.mgmt.subscription import SubscriptionClient
from azure.mgmt.authorization import AuthorizationManagementClient

# Set page config
st.set_page_config(page_title="AzRBAC-Insight", layout="wide", page_icon="🛡️")

# Custom CSS for Premium Look
st.markdown("""
    <style>
    .stMetric {
        background-color: rgba(255, 255, 255, 0.05);
        padding: 15px;
        border-radius: 10px;
        border: 1px solid rgba(255, 255, 255, 0.1);
    }
    .main {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    }
    </style>
    """, unsafe_allow_html=True)

# Title and Description
st.title("🛡️ AzRBAC-Insight")
st.markdown("""
Analyzing Azure Role-Based Access Control (RBAC) across multiple subscriptions.
**Fetch directly from Azure** (requires `az login`) or **Upload a CSV export**.
""")

# --- Helper Functions ---

@st.cache_resource
def get_credentials():
    # Docker Compose and a blank .env pass these through as empty strings, which
    # azure-identity treats as real (invalid) values. Drop them.
    for name in ("AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET", "AZURE_TENANT_ID"):
        if os.environ.get(name) == "":
            del os.environ[name]
    return DefaultAzureCredential()

CACHE_TTL_SECONDS = 600

# Cached functions raise on failure: Streamlit does not cache exceptions, so a
# failed call (e.g. before `az login`) is retried on the next run.
@st.cache_data(ttl=CACHE_TTL_SECONDS)
def get_subscriptions():
    cred = get_credentials()
    sub_client = SubscriptionClient(cred)
    subs = list(sub_client.subscriptions.list())
    # Display names are not unique in Azure; disambiguate so none is dropped.
    name_counts = Counter(sub.display_name for sub in subs)
    return {
        (f"{sub.display_name} ({sub.subscription_id})" if name_counts[sub.display_name] > 1
         else sub.display_name): sub.subscription_id
        for sub in subs
    }

@st.cache_data(ttl=CACHE_TTL_SECONDS)
def get_role_definitions(subscription_id):
    """Fetch role definitions to map GUIDs to names."""
    cred = get_credentials()
    auth_client = AuthorizationManagementClient(cred, subscription_id)
    role_defs = list(auth_client.role_definitions.list(scope=f"/subscriptions/{subscription_id}"))
    return {rd.id.split('/')[-1]: rd.role_name for rd in role_defs}

def extract_resource_name(scope):
    if not isinstance(scope, str) or not scope:
        return "Subscription Level"
    # Azure scopes are paths like /subscriptions/xxx/resourceGroups/yyy/...
    parts = scope.split('/')
    if len(parts) > 4:
        return parts[-1]
    return "Subscription Level"

@st.cache_data(ttl=CACHE_TTL_SECONDS)
def fetch_subscription_rbac(name, sub_id, role_map_items):
    """Fetch RBAC rows for one subscription. Raises on failure (never cached)."""
    role_map = dict(role_map_items)
    cred = get_credentials()
    auth_client = AuthorizationManagementClient(cred, sub_id)
    rows = []
    for ra in auth_client.role_assignments.list_for_subscription():
        role_def_id = ra.role_definition_id.split('/')[-1]
        rows.append({
            'Subscription': name,
            'Principal (ID)': ra.principal_id, # SDK only returns ID, Name requires Graph API
            'ObjectId': ra.principal_id,
            'RoleDefinitionName': role_map.get(role_def_id, role_def_id),
            'ObjectType': ra.principal_type,
            'Scope': ra.scope,
        })
    return rows

def fetch_all_rbac(selected_subs_dict):
    """Aggregate RBAC assignments from multiple subscriptions (UI lives here, uncached)."""
    all_data = []
    my_bar = st.progress(0, text="Fetching Azure Data...")

    total = len(selected_subs_dict)
    for i, (name, sub_id) in enumerate(selected_subs_dict.items()):
        my_bar.progress((i + 1) / total, text=f"Processing {name}...")
        try:
            try:
                role_map = get_role_definitions(sub_id)
            except Exception as e:
                st.warning(f"Could not load role names for {name}; showing role GUIDs: {e}")
                role_map = {}
            all_data.extend(fetch_subscription_rbac(name, sub_id, tuple(role_map.items())))
        except Exception as e:
            st.error(f"Failed to fetch for {name}: {e}")

    my_bar.empty()
    return pd.DataFrame(all_data)

def process_csv(uploaded_files):
    all_dfs = []
    try:
        for file in uploaded_files:
            temp_df = pd.read_csv(file)
            # Clean column names
            temp_df.columns = [col.strip().replace('\ufeff', '') for col in temp_df.columns]
            # Use filename (minus ext) as sub name if not present or generic
            sub_name = os.path.splitext(file.name)[0]
            # Clean up Azure Portal default suffix (e.g., _role-assignments-2024-05-16)
            for suffix in ["_role-assignments", "-role-assignments", " role-assignments"]:
                if suffix in sub_name:
                    sub_name = sub_name.split(suffix)[0]
            
            if 'Subscription' not in temp_df.columns:
                temp_df['Subscription'] = sub_name
            all_dfs.append(temp_df)
            
        if not all_dfs:
            return pd.DataFrame()
        return pd.concat(all_dfs, ignore_index=True)
    except Exception as e:
        st.error(f"Error processing CSV files: {e}")
        return pd.DataFrame()

# --- Sidebar ---

st.sidebar.header("📥 Data Input")

# Mode Selection
input_mode = st.sidebar.radio("Input Source", ["Azure SDK (Live)", "CSV Upload (Offline)"])

df = pd.DataFrame()

if input_mode == "Azure SDK (Live)":
    st.sidebar.subheader("🔌 Azure Connection")
    try:
        subscriptions = get_subscriptions()
    except Exception as e:
        subscriptions = {}
        st.sidebar.error(f"Error fetching subscriptions: {e}")
    if subscriptions:
        selected_sub_names = st.sidebar.multiselect("Select Subscriptions", 
                                                   options=list(subscriptions.keys()),
                                                   default=list(subscriptions.keys())[:1] if subscriptions else [])
        
        if st.sidebar.button("Fetch Data"):
            selected_dict = {name: subscriptions[name] for name in selected_sub_names}
            with st.spinner("Fetching data from Azure..."):
                df = fetch_all_rbac(selected_dict)
                if not df.empty:
                    st.session_state['df'] = df
                    st.sidebar.success(f"Fetched {len(df)} assignments!")
    else:
        st.sidebar.warning("No subscriptions found. Run 'az login' locally.")

else:
    st.sidebar.subheader("📄 Upload Reports")
    uploaded_files = st.sidebar.file_uploader("Choose CSV files (Azure Exports)", type="csv", accept_multiple_files=True)
    if uploaded_files:
        df = process_csv(uploaded_files)
        if not df.empty:
            st.session_state['df'] = df
            st.sidebar.success(f"Uploaded {len(uploaded_files)} files!")

# Load data from session state
if 'df' in st.session_state:
    df = st.session_state['df']

# --- Dashboard Logic ---

REQUIRED_COLUMNS = ['Subscription', 'RoleDefinitionName', 'ObjectType', 'ObjectId']

if not df.empty:
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        st.error(
            f"This data is missing required column(s): {', '.join(missing)}. "
            f"Expected columns: {', '.join(REQUIRED_COLUMNS + ['Scope'])}. "
            "Re-export from Azure Portal following docs/HOW_TO_GUIDE.md, or check your CSV headers."
        )
        st.stop()

    # Normalize display/filter labels together so missing values stay selectable.
    # Copy the frame to preserve the raw data shared by both ingestion paths.
    df = df.copy()
    filter_columns = ['Subscription', 'RoleDefinitionName', 'ObjectType']
    df[filter_columns] = df[filter_columns].astype('string').fillna('Unknown')

    # Add Resource Name helper - Scope is optional (live fetch always includes
    # it, but some CSV exports may not), so fall back to a sentinel rather
    # than a KeyError three sections down once "Resource Name" is expected.
    if 'Resource Name' not in df.columns:
        if 'Scope' in df.columns:
            df['Resource Name'] = df['Scope'].apply(extract_resource_name)
        else:
            df['Resource Name'] = "Unknown"

    # Filters
    st.sidebar.header("🔍 Filters")

    sub_list = sorted(df['Subscription'].unique())
    sel_subs = st.sidebar.multiselect("Subscriptions", sub_list, default=sub_list)
    
    role_list = sorted(df['RoleDefinitionName'].unique())
    sel_roles = st.sidebar.multiselect("Roles", role_list, default=role_list)

    type_list = sorted(df['ObjectType'].unique().astype(str).tolist())
    sel_types = st.sidebar.multiselect("Principal Types", type_list, default=type_list)

    # Apply Filters - consistent with Subscriptions/Principal Types above:
    # clearing every selection shows zero rows, not "no filter applied".
    filtered_df = df[df['Subscription'].isin(sel_subs)]
    filtered_df = filtered_df[filtered_df['ObjectType'].astype(str).isin(sel_types)]
    filtered_df = filtered_df[filtered_df['RoleDefinitionName'].isin(sel_roles)]

    # Metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Assignments", len(filtered_df))
    m2.metric("Unique Roles", filtered_df['RoleDefinitionName'].nunique())
    m3.metric("Principals", filtered_df['ObjectId'].nunique())
    m4.metric("Resources", filtered_df['Resource Name'].nunique())

    st.divider()

    # Visuals
    c1, c2 = st.columns(2)
    
    with c1:
        st.subheader("Top Roles")
        role_counts = filtered_df['RoleDefinitionName'].value_counts().reset_index().head(10)
        role_counts.columns = ['Role', 'Count']
        fig_roles = px.bar(role_counts, x='Count', y='Role', orientation='h', color='Count', template="plotly_dark")
        st.plotly_chart(fig_roles, width="stretch")

    with c2:
        st.subheader("Principal Distribution")
        type_counts = filtered_df['ObjectType'].value_counts().reset_index()
        type_counts.columns = ['Type', 'Count']
        fig_types = px.pie(type_counts, values='Count', names='Type', hole=0.4, template="plotly_dark")
        st.plotly_chart(fig_types, width="stretch")

    st.divider()

    # Table
    st.subheader("📋 Detailed Audit Logs")
    # Prefer a human-readable name when the data has one (live fetch never
    # does; CSV exports usually do); ObjectId is guaranteed by the
    # REQUIRED_COLUMNS check above, so it's always a safe final fallback.
    if 'Principal (ID)' in filtered_df.columns:
        p_col = 'Principal (ID)'
    elif 'DisplayName' in filtered_df.columns:
        p_col = 'DisplayName'
    else:
        p_col = 'ObjectId'
    st.dataframe(filtered_df[['Subscription', p_col, 'RoleDefinitionName', 'ObjectType', 'Resource Name']],
                 width="stretch", hide_index=True)

    if st.button("Clear Cache / Reset"):
        st.cache_data.clear()
        st.session_state.clear()
        st.rerun()

else:
    st.info("👋 Welcome! Fetch data from Azure or upload a CSV export to begin your RBAC audit.")
    
    with st.expander("Why AzRBAC-Insight?"):
        st.write("""
        Auditing RBAC via the Azure Portal can be tedious, especially when you need to see who has access to what 
        across dozens of subscriptions and thousands of resources. 
        
        **AzRBAC-Insight** was built to provide a unified, filterable view to:
        1. Identify over-privileged identities.
        2. Spot "Hotspot" resources with too many direct assignments.
        3. Compare permissions across multiple subscriptions in seconds.
        """)

# Footer
st.caption("Azure RBAC Insight - Built for Security Architects")
