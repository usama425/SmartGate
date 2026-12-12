frappe.pages["sg-room-board"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Room Board"), single_column: true });
	wrapper.board = new smart_gate.RoomBoard(page);
};

frappe.pages["sg-room-board"].on_page_show = (wrapper) => wrapper.board && wrapper.board.load();

smart_gate.RoomBoard = class RoomBoard {
	constructor(page) {
		this.page = page;
		this.day = page.add_field({ fieldname: "day", label: __("Day"), fieldtype: "Date", default: frappe.datetime.get_today(), change: () => this.load() });
		this.site = page.add_field({ fieldname: "site", label: __("Site"), fieldtype: "Link", options: "SG Site", change: () => this.load() });
		page.set_primary_action(__("New Booking"), () => frappe.new_doc("SG Booking"), "add");
		this.$root = $(`<div><p class="sg-muted">${__("Click a free half hour to book it.")}</p><div class="sg-board"></div></div>`).appendTo(page.main);
	}

	load() {
		smart_gate.call("room_board", { day: this.day.get_value(), site: this.site.get_value() || null }).then((d) => this.render(d));
	}

	render(d) {
		const e = smart_gate.e;
		const slots = [];
		for (let m = 7 * 60; m < 21 * 60; m += 30) slots.push(m);
		const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
		const minutes = (s) => {
			const t = String(s).slice(11, 16).split(":");
			return Number(t[0]) * 60 + Number(t[1]);
		};
		const head = slots.map((m) => (m % 60 ? `<th></th>` : `<th colspan="2">${hhmm(m)}</th>`)).join("");
		const rows = d.resources
			.map((r) => {
				const open = minutes(`0000-00-00 ${r.open_from}`);
				const close = minutes(`0000-00-00 ${r.open_to}`);
				const mine = d.bookings.filter((b) => b.resource === r.name);
				let cells = "";
				for (let i = 0; i < slots.length; i++) {
					const m = slots[i];
					const b = mine.find((x) => {
						const s = x.start.slice(0, 10) < d.day ? 0 : minutes(x.start);
						const en = x.end.slice(0, 10) > d.day ? 24 * 60 : minutes(x.end);
						return m >= s && m < en;
					});
					if (b) {
						let span = 1;
						while (i + span < slots.length) {
							const en = b.end.slice(0, 10) > d.day ? 24 * 60 : minutes(b.end);
							if (slots[i + span] < en) span++;
							else break;
						}
						cells += `<td colspan="${span}" class="sg-busy ${b.status === "Requested" ? "req" : ""}" data-b="${e(b.name)}" title="${e(b.title)}">${e(b.title)}</td>`;
						i += span - 1;
					} else if (m < open || m >= close) cells += `<td class="sg-closed"></td>`;
					else cells += `<td class="sg-free" data-r="${e(r.name)}" data-m="${m}"></td>`;
				}
				return `<tr><td class="sg-room">${smart_gate.link("SG Resource", r.name)} <span class="sg-muted">(${r.capacity || 1})</span></td>${cells}</tr>`;
			})
			.join("");
		this.$root.find(".sg-board").html(rows ? `<table><thead><tr><th>${__("Resource")}</th>${head}</tr></thead><tbody>${rows}</tbody></table>` : `<div class="sg-empty">${__("No resources yet.")}</div>`);
		this.$root.find(".sg-busy").on("click", (ev) => frappe.set_route("Form", "SG Booking", $(ev.currentTarget).data("b")));
		this.$root.find(".sg-free").on("click", (ev) => {
			const $c = $(ev.currentTarget);
			const start = `${d.day} ${hhmm(Number($c.data("m")))}:00`;
			frappe.prompt(
				[
					{ fieldname: "title", fieldtype: "Data", label: __("Title"), reqd: 1 },
					{ fieldname: "minutes", fieldtype: "Select", label: __("Length"), options: "30\n60\n90\n120\n180\n240", default: "60" },
					{ fieldname: "attendees", fieldtype: "Int", label: __("People"), default: 1 },
				],
				(v) =>
					smart_gate.call("quick_book", { resource: $c.data("r"), start, ...v }).then((r) => {
						frappe.show_alert({ message: r.status === "Requested" ? __("Booking requested") : __("Booked"), indicator: "green" });
						this.load();
					}),
				__("Book {0} at {1}", [$c.data("r"), hhmm(Number($c.data("m")))])
			);
		});
	}
};
