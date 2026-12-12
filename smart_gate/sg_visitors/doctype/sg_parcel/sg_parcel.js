frappe.ui.form.on("SG Parcel", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.status === "Received") {
			frm.add_custom_button(__("Collected"), () =>
				frappe.prompt({ fieldname: "collected_by", fieldtype: "Data", label: __("Collected by"), default: frappe.user.full_name(frm.doc.recipient) }, (v) => frm.call("collect", v).then(() => frm.reload_doc()))
			).addClass("btn-primary");
		}
	},
});
