frappe.views.calendar["SG Visit"] = {
	field_map: { start: "expected_arrival", end: "expected_departure", id: "name", title: "visitor_name" },
	filters: [{ fieldtype: "Link", fieldname: "site", options: "SG Site", label: __("Site") }],
	get_events_method: "frappe.desk.calendar.get_events",
};
