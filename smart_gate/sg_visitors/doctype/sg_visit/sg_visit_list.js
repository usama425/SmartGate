frappe.listview_settings["SG Visit"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		return smart_gate.indicator(doc.status);
	},
};
