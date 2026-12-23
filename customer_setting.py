
import streamlit as st
import re


def customer_setting_page(customer_id):

    st.title("⚙️ My Settings")
    st.caption("Manage your account and delivery preferences.")

    profile_tab, address_tab, notification_tab, security_tab = st.tabs([
        "My Profile",
        "Address",
        "Notifications",
        "Security"
    ])

    # PROFILE
    with profile_tab:
        st.subheader("Personal Information")

        with st.form("customer_profile_form"):

            name = st.text_input("Customer Name")
            email = st.text_input("Email Address")

            phone = st.text_input("Phone Number")

            st.text_input(
                "Customer ID",
                value=str(customer_id),
                disabled=True
            )

            save_profile = st.form_submit_button("Save Profile")

            if save_profile:

                if not name.strip():
                    st.error("Please enter your name.")

                elif phone and not re.fullmatch(r"[0-9]{10}", phone):
                    st.error("Enter a valid 10-digit phone number.")

                else:
                    st.success("Profile submitted successfully.")

    # ADDRESS  
    with address_tab:
        st.subheader("Delivery Address")

        with st.form("customer_address_form"):

            address = st.text_area("Address")

            city = st.text_input("City")

            pincode = st.text_input("Pincode")

            save_address = st.form_submit_button("Save Address")

            if save_address:

                if not address.strip():
                    st.error("Please enter your address.")

                elif not pincode.isdigit() or len(pincode) != 6:
                    st.error("Enter a valid 6-digit pincode.")

                else:
                    st.success("Address submitted successfully.")

    # NOTIFICATIONS
    with notification_tab:
        st.subheader("Notification Preferences")

        order_updates = st.toggle(
            "Order Status Updates",
            value=True
        )

        delay_alerts = st.toggle(
            "Delivery Delay Alerts",
            value=True
        )

        delivery_confirmation = st.toggle(
            "Delivery Confirmation",
            value=True
        )

        promotions = st.toggle(
            "Promotional Notifications",
            value=False
        )

        if st.button("Save Notification Preferences"):
            st.success("Notification preferences submitted.")

    # SECURITY
    with security_tab:
        st.subheader("Security & Privacy")

        with st.form("customer_password_form"):

            current_password = st.text_input(
                "Current Password",
                type="password"
            )

            new_password = st.text_input(
                "New Password",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm New Password",
                type="password"
            )

            change_password = st.form_submit_button("Change Password")

            if change_password:

                if not current_password or not new_password:
                    st.error("Please fill in all password fields.")

                elif len(new_password) < 8:
                    st.error("Password must contain at least 8 characters.")

                elif new_password != confirm_password:
                    st.error("Passwords do not match.")

                else:
                    st.warning(
                        "Connect this form to your secure password "
                        "verification and update function."
                    )

        st.divider()

        st.subheader("Account")

        st.warning(
            "Contact customer support to request account deactivation."
        )
