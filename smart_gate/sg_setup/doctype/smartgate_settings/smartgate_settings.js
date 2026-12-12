frappe.ui.form.on("SmartGate Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Load Demo Data"), () =>
			frappe.confirm(__("Create a demo site, gates, rooms, visitors, visits, a work permit, bookings and parcels?"), () =>
				frappe.call({ method: "smart_gate.api.load_demo", freeze: true, freeze_message: __("Creating demo data...") }).then((r) => frappe.msgprint(r.message))
			)
		);
		frm.add_custom_button(__("Run Scheduled Checks Now"), () => frappe.call({ method: "smart_gate.api.run_checks", freeze: true }).then(() => frappe.show_alert({ message: __("Done"), indicator: "green" })));
	},
});
