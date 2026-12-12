frappe.ui.form.on("SG Visit", {
	setup(frm) {
		frm.set_query("host", () => ({ filters: { enabled: 1, user_type: "System User" } }));
	},
	onload(frm) {
		if (frm.is_new() && !frm.doc.host) frm.set_value("host", frappe.session.user);
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const s = frm.doc.status;
		if (["Expected", "No Show"].includes(s)) {
			frm.add_custom_button(__("Check In"), () =>
				frappe.prompt(
					[
						{ fieldname: "agreement_name", fieldtype: "Data", label: __("Visitor's name to accept the agreement"), default: frm.doc.agreement_name || frm.doc.visitor_name },
						{ fieldname: "id_type", fieldtype: "Select", label: __("ID shown"), options: "\nNational ID\nPassport\nDriving Licence\nCompany ID\nOther" },
						{ fieldname: "id_number", fieldtype: "Data", label: __("ID number") },
					],
					(v) => frm.call("check_in_now", v).then((r) => {
						if (r.message && r.message.status === "Denied") frappe.msgprint({ title: __("Entry refused"), message: __("The visitor matched the watchlist."), indicator: "red" });
						frm.reload_doc();
					}),
					__("Check In")
				)
			).addClass("btn-primary");
			frm.add_custom_button(__("Resend Pass"), () => frm.call("resend_pass").then(() => frappe.show_alert({ message: __("Sent"), indicator: "green" })), __("Actions"));
			frm.add_custom_button(__("Cancel Visit"), () =>
				frappe.prompt({ fieldname: "reason", fieldtype: "Data", label: __("Reason") }, (v) => frm.call("cancel_visit", v).then(() => frm.reload_doc()))
			, __("Actions"));
		}
		if (s === "Checked In") {
			frm.add_custom_button(__("Check Out"), () => frm.call("check_out_now").then(() => frm.reload_doc())).addClass("btn-primary");
			frm.add_custom_button(__("Print Badge"), () =>
				window.open(`/api/method/frappe.utils.print_format.download_pdf?doctype=${encodeURIComponent(frm.doctype)}&name=${encodeURIComponent(frm.doc.name)}&format=${encodeURIComponent("SG Visitor Badge")}`)
			);
		}
		if (frm.doc.screening_result) frm.dashboard.add_comment(`<b>${__("Screening")}:</b> ${smart_gate.e(frm.doc.screening_result)}`, s === "Denied" ? "red" : "orange", true);
	},
});
