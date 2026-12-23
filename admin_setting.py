
import streamlit as st


def admin_settings_page():

    st.title("⚙️ Admin Settings")
    st.caption("Manage SmartLogix AI system preferences.")

    profile_tab, notification_tab, model_tab, environment_tab = st.tabs([
        "Profile",
        "Notifications",
        "Model Controls",
        "Environment"
    ])

    # PROFILE
    with profile_tab:
        st.subheader("Admin Profile")

        with st.form("admin_profile_form"):

            name = st.text_input("Name")
            email = st.text_input("Email")

            st.text_input(
                "Role",
                value="Admin",
                disabled=True
            )

            default_hub = st.selectbox(
                "Default Hub",
                ['HUB-LUC', 'HUB-CHE', 'HUB-BEN', 'HUB-MAD', 'HUB-AHM', 'HUB-DEL', 'HUB-CHA',
                   'HUB-GUR', 'HUB-HYD', 'HUB-GUW', 'HUB-MUM', 'HUB-BHU', 'HUB-NAG', 'HUB-PUN',
                 'HUB-KOC', 'HUB-COI', 'HUB-VIS', 'HUB-JAI', 'HUB-KOL', 'HUB-MYS']
            )

            region = st.selectbox(
                "Region",
                ["India", "Asia Pacific", "Europe", "North America"]
            )

            save_profile = st.form_submit_button("Save Profile")

            if save_profile:
                st.success("Profile submitted successfully.")

    # NOTIFICATIONS
    with notification_tab:
        st.subheader("Notification Preferences")

        order_alert = st.toggle(
            "Order Status Changes",
            value=True
        )

        delay_alert = st.toggle(
            "Predicted Delay Alerts",
            value=True
        )

        drone_alert = st.toggle(
            "Drone Maintenance Alerts",
            value=True
        )

        model_alert = st.toggle(
            "Model Drift Alerts",
            value=True
        )

        weekly_report = st.toggle(
            "Weekly Analytics Digest",
            value=False
        )

        if st.button("Save Notification Settings"):
            st.success("Notification preferences submitted.")

    # MODEL CONTROLS
    with model_tab:
        st.subheader("Model & Threshold Controls")

        confidence = st.slider(
            "Model Confidence Threshold",
            min_value=0.0,
            max_value=1.0,
            value=0.70,
            step=0.05
        )

        maintenance = st.slider(
            "Maintenance Risk Threshold",
            min_value=0.0,
            max_value=1.0,
            value=0.60,
            step=0.05
        )

        eta_alert = st.number_input(
            "ETA Delay Alert (Minutes)",
            min_value=1,
            max_value=120,
            value=15
        )

        if st.button("Save Model Settings"):
            st.success("Model settings submitted.")

    # ENVIRONMENT
    with environment_tab:
        st.subheader("Environment Information")

        st.info("SmartLogix AI System Information")

        st.write("Application: SmartLogix AI")
        st.write("Database: PostgreSQL")
        st.write("Environment: Production")
        st.write("Access Level: Administrator")
