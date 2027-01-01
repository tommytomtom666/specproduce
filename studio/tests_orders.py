"""Published configurators and orders with several positions. Without API calls."""
import json
from unittest import mock

from .ai import agents
from .design import changes
from .engine import postprocessing, preview
from .orders import publishing
from .pipeline import workflow
from .production import production
from .spec import configurator, rulebook
from .models import CustomerOrder, Order, Position, Publication, Version
from .tests import Basis


class Orders(Basis):
    def published(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        self.assertEqual(v.status, "done", v.error)
        self.client.post(f"/version/{v.pk}/publish", {"note": "First"})
        return v, Publication.objects.get()

    def add(self, p, **entries):
        with mock.patch.object(workflow, "launch", lambda x, ab=1: workflow.run_pass(x, ab)):
            return self.client.post(f"/configurator/{p.key}/position", {"qty": "1"} | entries)

    def test_a_publication_does_not_follow_the_project(self):
        v, p = self.published()
        self.assertContains(self.client.get(f"/configurator/{p.key}/"), 'data-input_field="width"')
        self.assertContains(self.client.get(f"/project/{v.design.project_id}/"), "Up to date")
        r = self.client.post(f"/version/{v.pk}/publish")   # nothing new
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Nothing has changed", status_code=400)
        k = configurator.load(v.design, v.data("spec.json"))
        next(f for f in k.groups[0].fields if f.parameter == "width").max = 90
        configurator.file(v.design).write_text(configurator.as_text(k), encoding="utf-8")
        book = rulebook.Rulebook(rules=[rulebook.Rule(id="RB-01", name="Wide needs thick", when=[{"quantity": "width", "op": ">", "value": 81}], then=[{"quantity": "length", "op": ">=", "value": 1}])])
        rulebook.save(v.design.project, book)
        self.assertContains(self.client.get(f"/project/{v.design.project_id}/"), "do not see this yet")
        self.assertEqual(self.add(p, width="95").status_code, 302)   # the published limits still count
        self.assertEqual(Position.objects.get().version.data("rules.json")["rules"], [])
        self.client.post(f"/version/{v.pk}/publish")
        two = Publication.objects.get(number=2)
        self.assertEqual(len(two.rules), 1)
        r = self.add(two, width="95", label="Too wide")
        self.assertContains(r, "allowed is", status_code=400)
        self.assertContains(r, 'value="Too wide"', status_code=400)
        self.assertRedirects(self.client.get(f"/design/{v.design_id}/configurator"), f"/configurator/{two.key}/")

    def test_positions_have_their_own_model_and_change_nothing_in_the_project(self):
        v, p = self.published()
        r = self.add(p, width="85", label="Size 43", qty="10")
        a = CustomerOrder.objects.get()
        self.assertRedirects(r, f"/customer_order/{a.number}/")
        self.add(p, width="90", label="Size 44", qty="5", order=a.number)
        self.add(p, width="90", label="Again", order=a.number)
        self.add(p, label="As it is", order=a.number)
        x, y, again, plain = a.positions.all()
        self.assertEqual([q["value"] for z in (x, y) for q in z.version.data("spec.json")["parameter"] if q["name"] == "width"], [85, 90])
        self.assertEqual((again.version, plain.version), (y.version, v))
        self.assertTrue(x.version.for_order and x.version.has("drawing.pdf"))
        b = v.design
        self.assertEqual((b.built, b.newest, changes.accepted(b)), (v, v, v))
        self.assertNotContains(self.client.get(f"/project/{b.project_id}/versions"), "Version 2")
        page = self.client.get(f"/customer_order/{a.number}/")
        for t in ("Size 43", "Size 44", "85 mm", "All documents as ZIP"):
            self.assertContains(page, t)
        self.assertContains(self.client.get(f"/configurator/{p.key}/?like={x.pk}"), 'value="85"')
        folder = x.version.folder
        self.client.post(f"/position/{x.pk}", {"remove": "1"})
        self.assertFalse(folder.exists())
        self.client.post(f"/position/{y.pk}", {"remove": "1"})   # still used by the position "Again"
        self.assertTrue(y.version.folder.exists())

    def test_request_and_release(self):
        v, p = self.published()
        production.put_choice(v.design, "", process=["laser_cutting"])
        self.add(p, width="80", label="Size 43", qty="10")
        a = CustomerOrder.objects.get()
        url = f"/customer_order/{a.number}/"
        self.assertEqual(self.client.post(url + "release").status_code, 400)
        self.client.post(url + "submit", {"name": "Shop", "due_date": "2027-02-01"})
        a.refresh_from_db()
        self.assertEqual((a.status, a.name, str(a.due_date)), ("requested", "Shop", "2027-02-01"))
        self.assertEqual(self.add(p, order=a.number).status_code, 400)
        self.assertEqual(self.client.post(url + "delete").status_code, 400)
        self.client.post(url + "give_back", {"reply": "Which colour?"})
        self.assertContains(self.client.get(url), "Which colour?")
        self.client.post(url + "submit", {"name": "Shop", "due_date": "2027-02-01"})
        self.assertContains(self.client.get("/orders"), "Requested")
        x = a.positions.get()
        with mock.patch.object(production, "obstacles", return_value={"blocked": [], "confirm": [{"id": "A9", "text": "Colour"}]}):
            r = self.client.post(url + "release")   # not confirmed: nothing is released
            self.assertContains(r, "Please confirm", status_code=409)
            self.assertFalse(Order.objects.exists())
            self.assertRedirects(self.client.post(url + "release", {"confirmed": x.pk}), url)
        fa = Order.objects.get()
        x.refresh_from_db()
        self.assertEqual((x.production, fa.qty, str(fa.due_date), fa.confirmed[0]["id"]), (fa, 10, "2027-02-01", "A9"))
        self.assertContains(self.client.get(url), fa.number)
        self.assertEqual(self.client.post(f"/project/{v.design.project_id}/delete").status_code, 409)

    def test_only_what_counts_can_be_published(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        open_one = workflow.create_version(v.design, "Larger", v, to_accept=True)
        Version.objects.filter(pk=open_one.pk).update(status="done")
        with self.assertRaisesMessage(ValueError, "in force"):
            publishing.publish(Version.objects.get(pk=open_one.pk))
        v.refresh_from_db()
        with mock.patch.object(production, "obstacles", return_value={"blocked": [{"id": "A1", "text": "Too heavy"}], "confirm": []}), self.assertRaisesMessage(ValueError, "Too heavy"):
            publishing.publish(v)

    def test_closed_and_german(self):
        v, p = self.published()
        self.client.post(f"/configurator/{p.key}/close", {"close": "1"})
        self.assertEqual(self.add(p).status_code, 400)
        self.client.post(f"/configurator/{p.key}/close")
        self.assertEqual(self.add(p).status_code, 302)
        a = CustomerOrder.objects.get()
        self.client.post("/language", {"language": "de", "next": "/"})
        self.assertContains(self.client.get(f"/configurator/{p.key}/"), "In den Auftrag")
        for url in (f"/customer_order/{a.number}/", f"/configurator/{p.key}/orders", "/orders", "/configurators"):
            self.assertContains(self.client.get(url), "Auftr")
        r = self.client.post(f"/configurator/{p.key}/preview", {"width": "9999"}, headers={"HX-Request": "true"})
        self.assertContains(r, "erlaubt ist")

    def test_the_configurator_is_configured_in_a_table(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        url = f"/design/{v.design_id}/configurator.yaml"
        self.assertContains(self.client.get(url), 'name="visible-width"')
        k = configurator.load(v.design, v.data("spec.json"))
        entries = {"form": "1", "title": "Bracket"}
        for f in k.groups[0].fields:
            entries |= {f"visible-{f.parameter}": "on", f"step-{f.parameter}": "1"}
        del entries["visible-depth"]
        r = self.client.post(url, entries | {"label-width": "How wide?", "max-width": "90,5", "choice-thickness": "3; 4", "group-thickness": "Sheet"})
        self.assertContains(r, "Saved.")
        k = configurator.load(v.design, v.data("spec.json"))
        f = {x.parameter: x for g in k.groups for x in g.fields}
        self.assertEqual((k.title, f["width"].label, f["width"].max, f["depth"].visible, f["thickness"].selection, k.groups[-1].name), ("Bracket", "How wide?", 90.5, False, [3, 4], "Sheet"))
        self.assertContains(self.client.post(url, entries | {"min-width": "90", "max-width": "80"}), "lower limit")
        self.assertContains(self.client.post(url, entries | {"min-width": "wide"}), "is not a number")


HOLE = {"id": "H1", "kind": "hole", "part": "", "area": "+z", "u": {"start": "min", "mm": 20}, "v": {"start": "centre", "mm": 0}, "d": 5, "through": "wall"}


class SpecialWishes(Orders):
    """Holes, cut-outs and wishes in words for one position."""
    def published(self, allowed="yes", edge=8):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        v.refresh_from_db()
        k = configurator.load(v.design, v.data("spec.json"))
        k.wishes = [configurator.Wishes(part=self.part(v), allowed=allowed, largest=12, edge=edge)]
        configurator.file(v.design).write_text(configurator.as_text(k), encoding="utf-8")
        self.client.post(f"/version/{v.pk}/publish")
        return v, Publication.objects.get()

    def part(self, v):
        return next((z["id"] for z in v.data("measurement.json").get("bom") or []), "")

    def hole(self, v, **other):
        return json.dumps([HOLE | {"part": self.part(v)} | other])

    test_a_publication_does_not_follow_the_project = test_positions_have_their_own_model_and_change_nothing_in_the_project = None
    test_request_and_release = test_only_what_counts_can_be_published = test_closed_and_german = test_the_configurator_is_configured_in_a_table = None

    def test_a_hole_belongs_to_one_position(self):
        v, p = self.published()
        self.assertContains(self.client.get(f"/configurator/{p.key}/"), 'id="manualform"')
        self.add(p, label="With hole", hand=self.hole(v, remark="cable"))
        a = CustomerOrder.objects.get()
        self.add(p, label="Without", order=a.number)
        self.add(p, label="Same hole", order=a.number, hand=self.hole(v, remark="cable"))
        x, y, z = a.positions.all()
        self.assertEqual((y.version, z.version), (v, x.version))
        self.assertEqual(x.version.status, "done", x.version.error)
        self.assertLess(x.version.data("measurement.json")["metrics"]["mass_kg"], v.data("measurement.json")["metrics"]["mass_kg"])
        self.assertFalse(postprocessing.listing(v))
        self.assertContains(self.client.get(f"/customer_order/{a.number}/"), "cable")

    def test_the_limits_of_the_publisher_count(self):
        v, p = self.published()
        for entry, text in ((self.hole(v, d=13), "too large"), (self.hole(v, part="K99"), "cannot be changed"), ("[{]", ""), (json.dumps([HOLE | {"part": self.part(v)}] * 21), "More than")):
            self.assertContains(self.add(p, hand=entry), text, status_code=400)
        self.assertFalse(Position.objects.exists())
        self.add(p, hand=self.hole(v, u={"start": "min", "mm": 6}))   # 3.5 mm are left, 8 are asked for
        x = Position.objects.get().version
        self.assertNotEqual(x.status, "done")
        self.assertIn("closer than 8 mm", x.error + json.dumps(x.data("measurement.json")) + json.dumps(x.data("hand_errors.json")))

    def test_wishes_in_words_and_on_loaded_parts_need_the_project(self):
        v, p = self.published("confirm")
        production.put_choice(v.design, "", process=["laser_cutting"])
        self.add(p, hand=self.hole(v), request="A holder for a camera")
        a = CustomerOrder.objects.get()
        url = f"/customer_order/{a.number}/"
        self.client.post(url + "submit", {"name": "Shop"})
        self.assertContains(self.client.get(url), "Start a change in the project")
        with mock.patch.object(production, "obstacles", side_effect=lambda v: {"blocked": [], "confirm": []}):
            self.assertContains(self.client.post(url + "release"), "Please confirm", status_code=409)
            self.client.post(url + "release", {"confirmed": a.positions.get().pk})
        texts = [x["text"] for x in Order.objects.get().confirmed]
        self.assertEqual(len(texts), 2, texts)
        self.assertContains(self.client.get(f"/project/{v.design.project_id}/?design={v.design_id}&wish=A+holder"), "A holder")

    def test_the_language_model_only_fills_in_the_form(self):
        v, p = self.published()
        entry = publishing.WishEntry(kind="hole", part=self.part(v), area="+z", u_from="min", u_mm=20, v_from="centre", v_mm=0, diameter=5, width=0, height=0, through="wall", remark="cable")
        url = f"/configurator/{p.key}/wish"
        def ask(entries, possible=True):
            answer = publishing.WishAnswer(possible=possible, entries=entries, understood="Done", request="" if possible else "Camera holder")
            chain = mock.Mock(with_structured_output=lambda *a, **k: mock.Mock(invoke=lambda m: answer))
            with mock.patch.object(agents, "key_present", return_value=True), mock.patch.object(agents, "language_model", return_value=chain):
                return self.client.post(url, {"text": "a 5 mm hole for the cable"}).json()
        r = ask([entry])
        self.assertEqual((r["entries"][0]["d"], r["entries"][0]["u"], r["request"]), (5, {"start": "min", "mm": 20}, ""))
        self.assertEqual(self.add(p, hand=json.dumps(r["entries"])).status_code, 302)
        self.assertIn("too large", ask([entry.model_copy(update={"diameter": 50})])["error"])   # the model cannot exceed the limits either
        self.assertEqual(ask([], False)["request"], "Camera holder")
        with mock.patch.object(agents, "key_present", return_value=False):
            self.assertIn("API key", self.client.post(url, {"text": "a 5 mm hole"}).json()["error"])

    def test_the_publisher_sets_the_limits_in_the_table(self):
        v = self.filled()
        workflow.run_pass(v, ab=3)
        n = self.part(v)
        url = f"/design/{v.design_id}/configurator.yaml"
        self.assertContains(self.client.get(url), 'name="wish-part"')
        k = configurator.load(v.design, v.data("spec.json"))
        entries = {"form": "1", "title": "Bracket"} | {f"visible-{f.parameter}": "on" for f in k.groups[0].fields} | {"wish-part": n}
        self.client.post(url, entries | {f"wish-{n}": "confirm", f"largest-{n}": "15", f"edge-{n}": "4"})
        self.assertEqual([(w.part, w.allowed, w.largest, w.edge) for w in configurator.load(v.design, v.data("spec.json")).wishes], [(n, "confirm", 15, 4)])
        self.assertContains(self.client.post(url, entries | {f"wish-{n}": "yes", f"largest-{n}": ""}), "largest size")

    def test_every_part_can_be_stretched_for_the_quick_preview(self):
        v, _ = self.published()
        preview.prepare(v)
        preview._preparing[v.pk].wait(120)
        d = json.loads((v.folder / preview.STRETCH).read_text())
        self.assertIn("width", d["steps"])
        self.assertIn("width", self.client.get(f"/version/{v.pk}/stretch").json()["steps"])
