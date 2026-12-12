frappe.query_reports["SG Room Utilisation"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.month_start(), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site" },
		{ fieldname: "resource_type", label: __("Type"), fieldtype: "Select", options: "\nMeeting Room\nDesk\nParking\nEquipment\nEvent Space" },
	],
};
