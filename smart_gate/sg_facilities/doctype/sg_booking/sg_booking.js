frappe.ui.form.on("SG Booking", {
	onload(frm) {
		if (frm.is_new() && !frm.doc.organiser) frm.set_value("organiser", frappe.session.user);
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const s = frm.doc.status;
		if (s === "Requested") {
			frm.add_custom_button(__("Approve"), () => frm.call("approve").then(() => frm.reload_doc())).addClass("btn-primary");
			frm.add_custom_button(__("Reject"), () => frappe.prompt({ fieldname: "reason", fieldtype: "Data", label: __("Reason") }, (v) => frm.call("reject", v).then(() => frm.reload_doc())));
		}
		if (s === "Confirmed") frm.add_custom_button(__("Check In"), () => frm.call("check_in").then(() => frm.reload_doc())).addClass("btn-primary");
		if (["Requested", "Confirmed", "Checked In"].includes(s)) {
			frm.add_custom_button(__("Cancel Booking"), () =>
				frappe.prompt(
					[
						{ fieldname: "reason", fieldtype: "Data", label: __("Reason") },
						{ fieldname: "series", fieldtype: "Check", label: __("Also cancel the later repeats"), hidden: !(frm.doc.recurring_parent || frm.doc.recurrence !== "None") },
					],
					(v) => frm.call("cancel_booking", v).then(() => frm.reload_doc())
				)
			, __("Actions"));
		}
		frm.add_custom_button(__("Room Board"), () => frappe.set_route("sg-room-board"), __("View"));
	},
});
