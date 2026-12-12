frappe.ui.form.on("SG Work Permit", {
	refresh(frm) {
		if (frm.is_new()) return;
		const s = frm.doc.status;
		if (s === "Draft") frm.add_custom_button(__("Request Approval"), () => frm.call("request").then(() => frm.reload_doc())).addClass("btn-primary");
		if (["Draft", "Requested", "Suspended"].includes(s)) {
			frm.add_custom_button(__("Approve"), () => frm.call("approve").then(() => frm.reload_doc()), __("Decision"));
			frm.add_custom_button(__("Reject"), () => frm.call("reject").then(() => frm.reload_doc()), __("Decision"));
		}
		if (s === "Approved") {
			frm.add_custom_button(__("Suspend"), () => frm.call("suspend").then(() => frm.reload_doc()), __("Decision"));
			(frm.doc.workers || []).forEach((w) =>
				frm.add_custom_button(`${w.on_site ? __("Sign Out") : __("Sign In")} ${w.worker_name}`, () =>
					frm.call("worker_move", { row: w.name, direction: w.on_site ? "Out" : "In" }).then(() => frm.reload_doc())
				, __("Workers"))
			);
		}
		if (["Approved", "Suspended"].includes(s)) {
			frm.add_custom_button(__("Close Permit"), () =>
				frappe.prompt({ fieldname: "note", fieldtype: "Small Text", label: __("Work finished, area handed back") }, (v) => frm.call("close_permit", v).then(() => frm.reload_doc()))
			, __("Decision"));
		}
	},
});
