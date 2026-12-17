import csv, json, pathlib, subprocess, sys, tempfile, unittest
import refresh_status as rs

OLD, NEW, NEXT = "2026-12-07T05:30:00Z", "2026-12-14T05:30:00Z", "2026-12-21T05:30:00Z"


class Status(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp())

    def file(self, name, at, rows):
        p = self.dir / name
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, ["sku", "region", "fetched_at", *rs.PRICES])
            w.writeheader()
            for sku, region, linux, spot in rows:
                w.writerow({"sku": sku, "region": region, "fetched_at": at, "linux_per_hour": linux, "linux_spot_per_hour": spot})
        return p

    def test_same_prices_is_a_check_not_a_change(self):
        a, b = self.file("a", OLD, [("X", "eastus", "6", "1")]), self.file("b", NEW, [("X", "eastus", "6", "1")])
        s = rs.status(a, b, {"last_price_change": OLD, "last_pay_as_you_go_change": None})
        self.assertEqual((s["last_checked"], s["last_price_change"], s["last_pay_as_you_go_change"]), (NEW, OLD, None))

    def test_no_history_stays_unknown(self):
        a, b = self.file("a", OLD, [("X", "eastus", "6", "1")]), self.file("b", NEW, [("X", "eastus", "6", "1")])
        self.assertIsNone(rs.status(a, b, {})["last_price_change"])

    def test_a_spot_change_does_not_move_the_pay_as_you_go_date(self):
        a, b = self.file("a", OLD, [("X", "eastus", "6", "1")]), self.file("b", NEW, [("X", "eastus", "6", "2")])
        s = rs.status(a, b, {"last_pay_as_you_go_change": OLD})
        self.assertEqual((s["last_price_change"], s["last_pay_as_you_go_change"], s["changed"]["linux_spot_per_hour"]), (NEW, OLD, 1))

    def test_a_new_region_is_a_change(self):
        a, b = self.file("a", OLD, [("X", "eastus", "6", "1")]), self.file("b", NEW, [("X", "eastus", "6", "1"), ("X", "westus", "7", "1")])
        self.assertEqual((rs.status(a, b, {})["rows_added"], rs.status(a, b, {})["last_price_change"]), (1, NEW))

    def test_an_older_file_is_refused(self):
        a, b = self.file("a", NEW, [("X", "eastus", "6", "1")]), self.file("b", OLD, [("X", "eastus", "6", "1")])
        with self.assertRaises(SystemExit):
            rs.status(a, b, {})

    def test_the_branch_moves_forward_without_touching_main(self):
        """The workflow's own save step, run against a throwaway remote whose main refuses pushes, as the real one does."""
        run = lambda *c, cwd=None, **k: subprocess.run(c, cwd=cwd, check=True, capture_output=True, text=True, **k).stdout.strip()
        remote, work = self.dir / "r.git", self.dir / "w"
        run("git", "init", "-q", "--bare", "-b", "main", str(remote))
        run("git", "clone", "-q", str(remote), str(work))
        for k, v in (("user.name", "t"), ("user.email", "t@example.com")):
            run("git", "config", k, v, cwd=work)
        (work / "data").mkdir()
        (work / "data/p.csv").write_text("1")
        run("git", "checkout", "-qb", "main", cwd=work)
        run("git", "add", "-A", cwd=work); run("git", "commit", "-qm", "start", cwd=work); run("git", "push", "-q", "origin", "main", cwd=work)
        hook = remote / "hooks/update"
        hook.write_text('#!/bin/sh\n[ "$1" = refs/heads/main ] && echo "Changes must be made through a pull request" && exit 1\nexit 0\n')
        hook.chmod(0o755)
        start = run("git", "rev-parse", "main", cwd=remote)
        for n in ("2", "3"):
            (work / "data/p.csv").write_text(n)
            subprocess.run(["bash", str(pathlib.Path(__file__).with_name("save_prices.sh")), f"Prices {n}"], cwd=work, check=True, capture_output=True)
            run("git", "checkout", "-q", "--", "data", cwd=work)
        self.assertEqual(run("git", "rev-parse", "main", cwd=remote), start)
        self.assertEqual(run("git", "show", "weekly-prices:data/p.csv", cwd=remote), "3")
        self.assertEqual(run("git", "log", "--format=%s", "weekly-prices", cwd=remote).split("\n"), ["Prices 3", "Prices 2", "start"])


if __name__ == "__main__":
    unittest.main()
