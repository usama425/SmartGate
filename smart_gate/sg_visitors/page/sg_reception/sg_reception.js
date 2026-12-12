frappe.pages["sg-reception"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Reception"), single_column: true });
	wrapper.desk = new smart_gate.Reception(page);
};

frappe.pages["sg-reception"].on_page_show = (wrapper) => wrapper.desk && wrapper.desk.load();

smart_gate.Reception = class Reception {
	constructor(page) {
		this.page = page;
		this.site = page.add_field({ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site", change: () => this.load() });
		this.gate = page.add_field({ fieldname: "gate", label: __("Gate"), fieldtype: "Link", options: "SG Gate", get_query: () => ({ filters: { site: this.site.get_value() || undefined } }) });
		page.set_primary_action(__("Walk-in"), () => this.walk_in(), "add");
		page.add_inner_button(__("Parcel Received"), () => frappe.new_doc("SG Parcel", { site: this.site.get_value() }));
		page.add_inner_button(__("Roll Call"), () => this.roll_call());
		this.$root = $(`<div class="sg-desk">
			<div class="sg-scan">
				<input class="form-control input-lg sg-code" placeholder="${__("Scan a pass, or type a badge code or visit number")}">
				<button class="btn btn-primary sg-go">${__("Find")}</button>
				<button class="btn btn-default sg-cam">${__("Camera")}</button>
			</div>
			<div class="sg-body"></div>
		</div>`).appendTo(page.main);
		this.$root.find(".sg-code").on("keydown", (e) => e.key === "Enter" && this.find());
		this.$root.find(".sg-go").on("click", () => this.find());
		this.$root.find(".sg-cam").on("click", () => {
			if (!frappe.ui.Scanner) return frappe.msgprint(__("Camera scanning needs a newer Frappe."));
			new frappe.ui.Scanner({ dialog: true, multiple: false, on_scan: (r) => this.find(r.decodedText, "QR Scan") });
		});
		setInterval(() => document.visibilityState === "visible" && $(page.wrapper).is(":visible") && this.load(), 60000);
	}

	load() {
		smart_gate.call("reception_data", { site: this.site.get_value() || null }).then((d) => {
			this.data = d;
			if (!this.site.get_value() && d.site) this.site.set_value(d.site);
			this.render();
		});
	}

	render() {
		const d = this.data;
		const e = smart_gate.e;
		const time = (s) => (s ? e(String(s).slice(11, 16)) : "");
		const expected = d.expected
			.map((v) => `<div class="sg-person"><div><div class="sg-who">${e(v.visitor_name)}${v.visitor_company ? ` <span class="sg-sub">· ${e(v.visitor_company)}</span>` : ""}</div>
				<div class="sg-sub">${time(v.expected_arrival)} · ${__("for {0}", [e(v.host_name)])}${v.purpose ? " · " + e(v.purpose) : ""}${v.agreement_accepted ? " · " + __("agreement accepted") : ""}</div></div>
				<button class="btn btn-sm btn-primary sg-in" data-v="${e(v.name)}">${__("Check In")}</button></div>`)
			.join("");
		const on = d.on_site
			.map((p) => {
				const late = p.reference_doctype === "SG Visit" && d.overstays[p.reference_name];
				return `<div class="sg-person"><div><div class="sg-who">${e(p.person_name)} <span class="sg-sub">· ${e(__(p.person_type))}${p.company ? " · " + e(p.company) : ""}</span></div>
					<div class="sg-sub">${__("since {0}", [time(p.since)])}${p.host_name ? " · " + __("host {0}", [e(p.host_name)]) : ""}${late ? ` · <span class="sg-flag">${__("{0} min over", [late])}</span>` : ""}</div></div>
					${p.person_type === "Visitor" ? `<button class="btn btn-sm btn-default sg-out" data-v="${e(p.reference_name)}">${__("Check Out")}</button>` : smart_gate.link(p.reference_doctype, p.reference_name, __("Open"))}</div>`;
			})
			.join("");
		this.$root.find(".sg-body").html(`
			<div class="sg-kpis">
				${smart_gate.kpi(__("Expected Today"), d.expected.length, "blue")}
				${smart_gate.kpi(__("On Site"), d.capacity ? `${d.on_site.length} / ${d.capacity}` : d.on_site.length, d.capacity && d.on_site.length >= d.capacity ? "red" : "green")}
				${smart_gate.kpi(__("Overstaying"), Object.keys(d.overstays).length, Object.keys(d.overstays).length ? "red" : "")}
				${smart_gate.kpi(__("Parcels Waiting"), d.parcels, d.parcels ? "orange" : "", smart_gate.url("SG Parcel") + "?status=Received")}
			</div>
			<div class="sg-grid-2">
				<div class="sg-panel"><h5>${__("Expected today")}</h5>${expected || `<div class="sg-empty">${__("Nobody else is expected today.")}</div>`}</div>
				<div class="sg-panel"><h5>${__("On site now")}</h5>${on || `<div class="sg-empty">${__("Nobody is on site.")}</div>`}</div>
			</div>`);
		this.$root.find(".sg-in").on("click", (ev) => this.open($(ev.currentTarget).data("v")));
		this.$root.find(".sg-out").on("click", (ev) =>
			smart_gate.call("desk_check_out", { visit: $(ev.currentTarget).data("v"), gate: this.gate.get_value() || null }).then(() => this.load())
		);
	}

	find(code, method) {
		code = code || this.$root.find(".sg-code").val();
		smart_gate.call("scan", { code }).then((r) => {
			this.$root.find(".sg-code").val("");
			if (!r.ok) return frappe.msgprint({ message: r.message, indicator: "red" });
			if (r.warning) frappe.show_alert({ message: r.warning, indicator: "orange" });
			const v = r.visit;
			if (v.status === "Checked In") {
				frappe.confirm(__("{0} is on site. Check them out?", [v.visitor]), () =>
					smart_gate.call("desk_check_out", { visit: v.name, gate: this.gate.get_value() || null, method: method || "Badge Code" }).then(() => this.load())
				);
			} else this.check_in_dialog(v, method || (code.startsWith("SG1.") ? "QR Scan" : "Badge Code"));
		});
	}

	open(name) {
		smart_gate.call("scan", { code: name }).then((r) => r.ok && this.check_in_dialog(r.visit, "Manual"));
	}

	check_in_dialog(v, method) {
		const needId = this.data.capture_id && !v.has_id;
		const d = new frappe.ui.Dialog({
			title: __("Check in {0}", [v.visitor]),
			fields: [
				{ fieldtype: "HTML", fieldname: "info", options: `<p>${__("Visiting {0}", [smart_gate.e(v.host)])}${v.purpose ? " · " + smart_gate.e(v.purpose) : ""}${v.needs_escort ? ` · <b>${__("needs an escort")}</b>` : ""}${v.guests.length ? "<br>" + __("With {0}", [smart_gate.e(v.guests.join(", "))]) : ""}</p>` },
				{ fieldtype: "Select", fieldname: "id_type", label: __("ID shown"), options: "\nNational ID\nPassport\nDriving Licence\nCompany ID\nOther", reqd: needId, hidden: !needId },
				{ fieldtype: "Data", fieldname: "id_number", label: __("ID number"), reqd: needId, hidden: !needId },
				{ fieldtype: "HTML", fieldname: "agreement", options: v.needs_agreement && !v.agreement_name ? `<div class="sg-panel small">${smart_gate.e(this.data.agreement || "")}</div>` : "" },
				{ fieldtype: "Data", fieldname: "agreement_name", label: __("Visitor types their name to accept"), reqd: v.needs_agreement && !v.agreement_name, hidden: !(v.needs_agreement && !v.agreement_name) },
			],
			primary_action_label: __("Check In"),
			primary_action: (values) =>
				smart_gate
					.call("desk_check_in", { visit: v.name, ...values, gate: this.gate.get_value() || null, method })
					.then((r) => {
						d.hide();
						if (r.status === "Denied") frappe.msgprint({ title: __("Entry refused"), message: __("{0} matched the watchlist. A manager has been told.", [smart_gate.e(v.visitor)]), indicator: "red" });
						else frappe.show_alert({ message: __("{0} checked in · badge {1}", [v.visitor, r.badge_code || ""]), indicator: "green" });
						this.load();
					}),
		});
		d.show();
	}

	walk_in() {
		const d = new frappe.ui.Dialog({
			title: __("Walk-in visitor"),
			fields: [
				{ fieldtype: "Data", fieldname: "full_name", label: __("Name"), reqd: 1 },
				{ fieldtype: "Data", fieldname: "company", label: __("Company") },
				{ fieldtype: "Data", fieldname: "phone", label: __("Phone") },
				{ fieldtype: "Link", fieldname: "host", label: __("Visiting"), options: "User", reqd: 1, get_query: () => ({ filters: { user_type: "System User", enabled: 1 } }) },
				{ fieldtype: "Select", fieldname: "purpose", label: __("Purpose"), options: ["", ...this.data.reasons].join("\n") },
				{ fieldtype: "Float", fieldname: "hours", label: __("Staying for (hours)"), default: 2 },
			],
			primary_action_label: __("Register"),
			primary_action: (values) =>
				smart_gate.call("walk_in", { ...values, site: this.site.get_value() || null }).then((v) => {
					d.hide();
					this.check_in_dialog(v, "Manual");
				}),
		});
		d.show();
	}

	roll_call() {
		frappe.prompt({ fieldname: "reason", fieldtype: "Select", label: __("Reason"), options: "Drill\nFire\nOther Emergency", default: "Drill" }, (v) =>
			smart_gate.call("start_roll_call", { site: this.site.get_value(), reason: v.reason }).then((name) => frappe.set_route("Form", "SG Roll Call", name))
		, __("Start Roll Call"));
	}
};
