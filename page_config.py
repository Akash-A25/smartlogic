"""Default content for the SmartLogix landing page."""

PAGE_CONFIG = {
    "brand": {"name": "SmartLogix", "accent": "AI"},
    "navigation": ["Capabilities", "Workflow", "Stack", "AI Modules"],
    "hero": {
        "badge": "HCL GUVI Final Project · Logistics & Supply Chain",
        "title": "SmartLogix",
        "accent": "AI",
        "subtitle": "AI-powered logistics and autonomous delivery",
        "description": (
            "SmartLogix uses saved machine-learning models to recommend a delivery mode "
            "and estimate delivery time. Explore sample predictions alongside this "
            "project's order, fleet and drone telemetry data. This demo does not dispatch live orders."
        ),
        "primary_action": "Launch the platform",
        "secondary_action": "Sign in with Face ID",
        "technology": [
            "🧠 Saved ML models",
            "📦 Delivery-time prediction",
            "👁️ YOLO drone inspection",
            "🧭 Route optimization",
            "☁️ AWS Cloud",
        ],
    },
    "stats": [
        {"value": "12367", "label": "Orders in supplied data"},
        {"value": "98.5%", "label": "On-time in supplied data"},
        {"value": "6", "label": "Transport modes"},
        {"value": "736", "label": "Fleet vehicles in data"},
        {"value": "42,629", "label": "Drone telemetry records"},
    ],
    "capabilities": {
        "eyebrow": "WHAT IT DOES",
        "title": "One decision engine behind every shipment",
        "description": (
            "Traditional logistics picks a transport mode by habit. SmartLogix AI picks it "
            "from distance, weight, fragility, weather, traffic, fleet availability, battery "
            "state and cost — for every order, every time."
        ),
        "items": [
            ("◉", "Intelligent Mode Selection", "A six-class classifier ranks Drone, Bike, Van, Truck, Air Cargo and Ship — behind a hard constraint mask that makes physically impossible choices unrepresentable."),
            ("▦", "Optimised Routes & Fleet Allocation", "A vehicle routing solver respects capacity, range, battery reserve, driver shifts and time windows — measured against the naive route, not assumed."),
            ("◷", "ETA Prediction", "Delivery time regression with an 80% interval, re-estimated live from remaining distance, congestion and destination weather."),
            ("♧", "Predictive Maintenance", "Rolling telemetry windows predict motor temperature, vibration slope, battery decay and cycles since service — before a fault can ground an aircraft."),
            ("◎", "Drone Damage Detection", "Upload an inspection photo and a YOLO-class detector flags broken propellers, frame cracks, motor, landing-gear and battery damage."),
            ("◌", "RAG Assistant & AI Agents", "Support, logistics, recommendation and maintenance agents answer over live orders, delivery logs, the catalogue and policy documents — with citations."),
        ],
    },
    "workflow": {
        "eyebrow": "END-TO-END",
        "title": "From order placed to customer delighted",
        "description": "A reference shipment flow showing how the project data and models fit together. External cloud integrations are not connected in this demo.",
        "steps": [
            ("🧾", "Customer Places Order", "Order placed with delivery details.", "CloudWatch.API Gateway"),
            ("📋", "Order Management", "Validated, priced and stored.", "EC2 FastAPI · Local Database · outbox"),
            ("🧠", "ML Classification", "Predicts the best of six modes.", "SageMaker slx-mode-xgb-prod"),
            ("🗺️", "Route Optimization", "Best route under real constraints.", "EventBridge → Lambda · OR-Tools"),
            ("🚚", "Fleet Allocation", "Optimal vehicle or drone assigned.", "Local Database  + DynamoDB live battery"),
            ("⏱️", "ETA Prediction", "Delivery time with an 80% interval.", "SageMaker slx-eta-regressor"),
            ("🛫", "Delivery Execution", "Dispatched to driver or pilot apps.", "SNS topic slx-dispatch"),
            ("🔍", "Drone Inspection (CV)", "Damage detected from inspection photos.", "YOLOv11"),
            ("🛠️", "Predictive Maintenance", "Failures predicted before they happen.", "Hourly rule · SageMaker"),
            ("🗄️", "Data Storage & Logs", "Events, telemetry and traces archived.", "Local Database · CloudWatch"),
            ("🤖", "AI Agents & Chatbot", "RAG assistance for users and operators.", "Bedrock · OpenSearch vectors"),
        ],
    },
    "modules": {
        "eyebrow": "MODEL EVALUATION",
        "title": "Measured model performance",
        "items": [
            ("Transport Mode Classifier", "Six classes · notebook 20% stratified test split", "Accuracy · weighted F1", "97.84% · 97.84%", None),
            ("Delivery Time Estimator", "Notebook 30% test split · prediction error in hours", "MAE · R²", "0.99 h · 0.979", None),
            ("Fleet Status Classifier", "Six status classes · notebook 20% test split", "Weighted recall", "93.22%", None),
            ("Drone Damage Detector", "YOLO checkpoint validation · false alarm share¹", "Recall · false alarms · mAP@50–95", "22.00% · 26.88% · 22.06%", None),
        ],
    },
    "stack": {
        "eyebrow": "BUILT ON",
        "title": "Cloud-native by design",
        "description": (
            "This prototype runs in Streamlit, uses AWS Cloud for account data, and loads "
            "the saved Python model pipelines and CSV datasets from the project."
        ),
        "chips": [
            "Python", "Streamlit", "AWS Cloud", "Pandas", "scikit-learn",
            "LightGBM", "Computer Vision", "YOLO", "Logistics Data",
            "Delivery Prediction", "Fleet Maintenance",
        ],
    },
    "cta": {
        "title": "Deliver the right package, through the right mode, on the right route, at the right time.",
        "description": "Explore how intelligent mode selection, route optimisation and fleet health work together.",
        "button_label": "Explore capabilities",
        "caption": "AWS Cloud-backed login and customer sign-up",
    },
    "footer": {
        "left": "SmartLogix AI · HCL GUVI Capstone Project",
        "right": "Logistics & Supply Chain · ML · DL · CV · NLP · LLM · Agents · AWS",
    },
    "tour": {
        "landing_title": "Capabilities",
        "landing_text": "Six delivery modes, one decision engine behind every shipment.",
    },
    "login": {
        "eyebrow": "OPERATIONS CONSOLE",
        "title": "Intelligent logistics, from order to doorstep.",
        "description": "Sign in to the operations console — mode selection, ETA prediction, route optimisation, drone inspection and the AI assistant.",
        "features": [
            "Six-mode decision engine",
            "Autonomous drone dispatch",
            "Computer-vision fleet inspection",
            "RAG assistant & AI agents",
        ],
        "form_title": "Welcome back",
        "form_description": "Sign in to your SmartLogix operations console.",
        "prototype_notice": "Accounts use the shared RDS user_auth table. Customer sign-up requires a matching email in the customers table.",
        "admin_setup_notice": "Admins use the same user_auth table as customers. Admin accounts must be provisioned by an administrator; public sign-up cannot create or promote one.",
    },
}
