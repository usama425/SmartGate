frappe.ui.form.on("SG Roll Call", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.status !== "Open") return;
		frm.add_custom_button(__("Everyone Not Checked Is Safe"), () => {
			(frm.doc.people || []).forEach((p) => p.status === "Not Checked" && frappe.model.set_value(p.doctype, p.name, "status", "Safe"));
			frm.save();
		});
		frm.add_custom_button(__("Close Roll Call"), () => frm.call("close_roll_call").then(() => frm.reload_doc())).addClass("btn-primary");
		frm.dashboard.set_headline(`${__("Safe")} <b>${frm.doc.safe}</b> · ${__("Missing")} <b class="sg-fail">${frm.doc.missing}</b> · ${__("Of")} ${frm.doc.total}`);
	},
});
