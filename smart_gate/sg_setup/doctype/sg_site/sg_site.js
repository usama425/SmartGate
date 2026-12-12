frappe.ui.form.on("SG Site", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Start Roll Call"), () =>
			frappe.prompt({ fieldname: "reason", fieldtype: "Select", label: __("Reason"), options: "Drill\nFire\nOther Emergency", default: "Drill" }, (v) =>
				frappe.call({ method: "smart_gate.api.start_roll_call", args: { site: frm.doc.name, reason: v.reason } }).then((r) => frappe.set_route("Form", "SG Roll Call", r.message))
			)
		).addClass("btn-danger");
		frm.add_custom_button(__("Reception"), () => frappe.set_route("sg-reception"), __("View"));
	},
});
