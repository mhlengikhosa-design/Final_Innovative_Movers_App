import streamlit as st
import streamlit.components.v1 as components
from web3 import Web3
from streamlit_js_eval import streamlit_js_eval
import config
import json

# --- 1. INITIALIZATION & SESSION STATE ---
if 'wallet' not in st.session_state:
    st.session_state.wallet = None

# This tracks which sub-page is currently "active"
if 'active_page' not in st.session_state:
    st.session_state.active_page = "Overview / Dashboard"

# --- WEB3 INITIALIZATION ---
w3 = Web3(Web3.HTTPProvider(config.RPC_URL))
contract = w3.eth.contract(address=w3.to_checksum_address(config.CONTRACT_ADDRESS), abi=config.CONTRACT_ABI)

# --- PAGE SETUP ---
st.set_page_config(page_title=config.APP_NAME, layout="wide")

# --- WALLET INTEGRATION FUNCTION ---
def wallet_integration():
    with st.sidebar:
        st.header("Wallet Connection")
        # 1. MetaMask Link
        res = streamlit_js_eval(
            js_expressions="window.ethereum.request({ method: 'eth_requestAccounts' }).then(accounts => accounts[0])",
            want_output=True,
            key="metamask_check"
        )
        
        # If MetaMask returns an address, save it to session state
        if res:
            st.session_state.wallet = res

        # 2. Manual Backup (Keep this for troubleshooting)
        manual_address = st.text_input("Or paste Wallet Address manually:", value=st.session_state.wallet if st.session_state.wallet else "")
        if manual_address:
            st.session_state.wallet = manual_address

        if st.session_state.wallet:
            st.success(f"Active: {st.session_state.wallet[:6]}...{st.session_state.wallet[-4:]}")
            return st.session_state.wallet.strip() 
        return None

# --- TRANSACTION HELPER ---
def send_transaction(func_name, params, user_address):
    try:
        with st.spinner("Preparing Blockchain Transaction..."):
            # 1. Get the current gas price from the network
            current_gas_price = w3.eth.gas_price 
            
            data = contract.encode_abi(func_name, params)
            tx_dict = {
                "from": user_address,
                "to": config.CONTRACT_ADDRESS,
                "data": data,
                "chainId": hex(config.CHAIN_ID),
                "gas": hex(500000), 
                # 2. Set a real gas price (adding a 20% buffer for speed)
                "gasPrice": hex(int(current_gas_price * 1.2)) 
            }
            
            js_code = f"window.ethereum.request({{ method: 'eth_sendTransaction', params: [{json.dumps(tx_dict)}] }})"
            tx_hash = streamlit_js_eval(js_expressions=js_code, want_output=True, key=f"tx_{func_name}_{st.session_state.wallet[-4:]}")
            
            if tx_hash:
                st.success("✅ Transaction Submitted to Sepolia!")
                st.markdown(f"**[View on Etherscan](https://sepolia.etherscan.io/tx/{tx_hash})**")
            else:
                st.warning("⚠️ Action Required: Please open MetaMask and check for a pending request.")
    except Exception as e:
        # This catch-all helps you see if the error is 'Insufficient Funds'
        st.error(f"❌ Blockchain Error: {str(e)}")

# --- UI HEADER ---
def render_header():
    try:
        st.image(config.LOGO_PATH, width=200)
    except:
        st.title(config.APP_NAME)
    st.caption(f"**{config.TAGLINE}**")
    st.divider()

# --- START UI EXECUTION ---
render_header()
active_user = wallet_integration()

# --- 2. DYNAMIC SIDEBAR LOGIC (FIXED POSITION) ---
# We define 'menu' here so that line 87 (and others) can see it!
nav_options = ["Overview / Dashboard"]
if st.session_state.active_page != "Overview / Dashboard":
    nav_options.append(st.session_state.active_page)

menu = st.sidebar.radio("Navigation", nav_options)

# --- ROLE CONFIGURATION ---
ADMIN_WALLET = "0xb0d638A42CE7bdf9201b1420195aA1e2093aa597"

# --- PORTAL LOGIC (THE LANDING PAGE) ---
if menu == "Overview / Dashboard":
    st.markdown("<h1 style='text-align: center;'>Select Your Portal</h1>", unsafe_allow_html=True)
    
    if active_user:
        st.info(f"Connected Wallet: {active_user}")
    else:
        st.warning("Please link your MetaMask wallet in the sidebar to access portals.")

    col1, col2, col3, col4 = st.columns(4)

    # 1. ADMIN PORTAL (Restricted)
    with col1:
        st.markdown("### 🛡️ Admin")
        if st.button("Access Audit Suite", use_container_width=True):
            if active_user and active_user.lower() == ADMIN_WALLET.lower():
                st.session_state.active_page = "Admin Audit"
                st.rerun()
            else:
                st.error("Access Denied: Admin wallet required.")

    # 2. DROPSHIPPER PORTAL (Open Access)
    with col2:
        st.markdown("### 📦 Dropshipper")
        if st.button("Access Dispatch Suite", use_container_width=True):
            st.session_state.active_page = "Create Shipment"
            st.rerun()

    # 3. FORWARDER PORTAL (Open Access)
    with col3:
        st.markdown("### 🚛 Forwarder")
        if st.button("Access Logistics Hub", use_container_width=True):
            st.session_state.active_page = "Update Logistics"
            st.rerun()

    # 4. BUYER PORTAL (Open Access)
    with col4:
        st.markdown("### 👤 Buyer")
        if st.button("Access Tracking", use_container_width=True):
            st.session_state.active_page = "Customer Feedback"
            st.rerun()

    st.divider()
    f1, f2 = st.columns(2)
    with f1:
        st.write("### 🔵 Contact Us")
        st.write(f"Email: {config.CONTACT_EMAIL}")
    with f2:
        st.write("### 🌐 Network Status")
        st.write("System: **Live** | Network: **Sepolia Testnet**")

# --- INDIVIDUAL PORTAL PAGES ---
elif menu == "Admin Audit":
    st.header("Price & Compliance Audit")
    shipment_id = st.text_input("Look up Shipment ID")
    
    if shipment_id:
        shipment_data = contract.functions.shipments(shipment_id).call()
        if shipment_data[6]: # exists
            col1, col2 = st.columns(2)
            with col1:
                total_wei = contract.functions.getTotalPrice(shipment_id).call()
                total_zar = float(total_wei / (10**18 / 60000))
                st.metric("Total Final Cost", f"R{total_zar:.2f}")
            
            with col2:
                is_verified = shipment_data[5] 
                st.write(f"Verification Status: {'✅ Verified' if is_verified else '❌ Pending'}")
            
            if not is_verified:
                if st.button("Confirm & Verify Shipment"):
                    send_transaction("adminVerify", [shipment_id], active_user)
        else:
            st.warning("Shipment ID not found in the blockchain records.")

elif menu == "Create Shipment":
    st.header("Register New Shipment")
    with st.form("dropshipper_form"):
        shipment_id = st.text_input("Tracking ID")
        description = st.text_input("Item Description")
        price_zar = st.number_input("Wholesale Price (ZAR)", min_value=0.0)
        if st.form_submit_button("Create Shipment"):
            price_in_wei = int(price_zar * (10**18 / 60000))
            send_transaction("createShipment", [shipment_id, description, price_in_wei], st.session_state.wallet)

elif menu == "Update Logistics":
    st.header("Logistics Operations")
    shipment_id = st.text_input("Enter Tracking ID to Load Details", key="log_id")

    if shipment_id:
        try:
            shipment_data = contract.functions.shipments(shipment_id).call()
            if not shipment_data[6]:
                st.error("Tracking ID not found.")
            else:
                existing_charge_wei = shipment_data[3]
                existing_charge_zar = float(existing_charge_wei / (10**18 / 60000))
                
                with st.form("logistics_prevention_form"):
                    st.subheader("Update Shipment")
                    if existing_charge_wei > 0:
                        st.warning(f"💰 Shipping Charge is already set to R{existing_charge_zar:.2f}")
                        price_zar = st.number_input("Shipping Charge (ZAR)", value=existing_charge_zar, disabled=True)
                    else:
                        st.success("No shipping charge recorded yet.")
                        price_zar = st.number_input("Set Shipping Charge (ZAR)", min_value=0.0, step=1.0)
                    
                    status_option = st.selectbox("Update Physical Status", 
                        ["Package Collected", "In Transit", "Out for Delivery", "Delivered"])
                    
                    if st.form_submit_button("Sync to Blockchain"):
                        if st.session_state.wallet:
                            final_price_wei = int(price_zar * (10**18 / 60000))
                            params = [shipment_id, status_option, final_price_wei]
                            send_transaction("updateStatus", params, st.session_state.wallet)
                        else:
                            st.error("Please link your wallet in the sidebar.")
        except Exception as e:
            st.error(f"Error loading shipment: {e}")

elif menu == "Customer Feedback":
    st.header("Shipment Details & Feedback")
    shipment_id = st.text_input("Enter your Tracking ID to view details", key="buyer_search")

    if shipment_id:
        try:
            ship_data = contract.functions.shipments(shipment_id).call()
            if not ship_data[6]:
                st.error("Tracking ID not found.")
            else:
                total_wei = contract.functions.getTotalPrice(shipment_id).call()
                total_zar = float(total_wei / (10**18 / 60000))
                
                st.subheader(f"Shipment Status: {ship_data[4]}")
                col1, col2, col3 = st.columns(3)
                col1.metric("Item", ship_data[1])
                col2.metric("Total Final Price", f"R{total_zar:.2f}")
                col3.write("**Includes:** Wholesale + Shipping")

                st.divider()
                st.subheader("Rate Your Experience")
                existing_review = contract.functions.reviews(shipment_id).call()
                
                if existing_review[2]:
                    st.info(f"You previously rated this: {existing_review[0]}/5 Stars")
                    st.write(f"**Your Comment:** {existing_review[1]}")
                else:
                    with st.form("feedback_form"):
                        rating = st.slider("Rating (1-5)", 1, 5, 5)
                        comment = st.text_area("Tell us about the service...")
                        if st.form_submit_button("Submit Final Feedback"):
                            if st.session_state.wallet:
                                params = [shipment_id, int(rating), comment]
                                send_transaction("submitFeedback", params, st.session_state.wallet)
                            else:
                                st.error("Please link your wallet to submit feedback.")
        except Exception as e:
            st.error(f"Error fetching shipment data: {e}")