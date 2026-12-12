frappe.query_reports["SG Site Occupancy"] = {
	filters: [
		{ fieldname: "day", label: __("Day"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site" },
	],
};
