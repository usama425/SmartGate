frappe.query_reports["SG Booking No-Shows"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "organiser", label: __("Organiser"), fieldtype: "Link", options: "User" },
	],
};
