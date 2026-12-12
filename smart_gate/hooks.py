app_name = "smart_gate"
app_title = "SmartGate"
app_publisher = "Usama Abdullah"
app_description = "Visitor and facility management: QR visitor passes, reception desk, screening, contractor permits, gate logs and occupancy, evacuation roll calls, room and desk bookings and parcels"
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
required_apps = ["frappe"]

add_to_apps_screen = [
	{
		"name": "smart_gate",
		"logo": "/assets/smart_gate/images/smartgate-logo.svg",
		"title": "SmartGate",
		"route": "/desk/smartgate",
		"has_permission": "smart_gate.utils.roles.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/smart_gate/css/smart_gate.css"
app_include_js = "/assets/smart_gate/js/smart_gate.js"
web_include_css = "/assets/smart_gate/css/smart_gate_web.css"

# Installation
after_install = "smart_gate.install.after_install"
after_migrate = "smart_gate.install.after_migrate"
before_uninstall = "smart_gate.install.before_uninstall"
before_tests = "smart_gate.install.before_tests"

# Visitors open their pass and fill in their details here, through a link with a token
website_route_rules = [{"from_route": "/visit/<token>", "to_route": "visit"}]

scheduler_events = {
	"cron": {
		# release unclaimed bookings, complete finished ones, overstay alerts
		"*/15 * * * *": ["smart_gate.tasks.every_fifteen_minutes"],
	},
	# no-shows, parcel reminders, occupancy
	"daily": ["smart_gate.tasks.daily"],
}

jinja = {"methods": ["smart_gate.utils.badges.qr_data_uri"]}
