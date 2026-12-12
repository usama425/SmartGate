frappe.views.calendar["SG Booking"] = {
	field_map: { start: "start", end: "end", id: "name", title: "title" },
	filters: [{ fieldtype: "Link", fieldname: "resource", options: "SG Resource", label: __("Resource") }],
	get_events_method: "frappe.desk.calendar.get_events",
};
