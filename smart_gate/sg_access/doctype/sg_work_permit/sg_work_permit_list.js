frappe.listview_settings["SG Work Permit"] = {
	add_fields: ["status", "valid_to"],
	get_indicator(doc) {
		if (doc.status === "Approved" && doc.valid_to < frappe.datetime.get_today()) return [__("Expired"), "red", "valid_to,<,Today"];
		return smart_gate.indicator(doc.status);
	},
};
