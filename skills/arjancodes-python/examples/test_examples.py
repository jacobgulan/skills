"""Observable contract tests for the original examples, without external services."""
from dataclasses import FrozenInstanceError
import sqlite3
import unittest

from design_example import (
    CapacityUnavailable, InMemoryCapacity, ParcelCount, Route, allocate, standard_route,
)
from transaction_example import create_database, register_batch


class DesignTests(unittest.TestCase):
    def test_count_rejects_invalid_runtime_values(self) -> None:
        for value in (0, -1, True, 1.5, "2", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ParcelCount(value)

    def test_value_cannot_be_reassigned(self) -> None:
        count = ParcelCount(2)
        with self.assertRaises(FrozenInstanceError):
            count.value = 9

    def test_policy_boundary(self) -> None:
        self.assertEqual(standard_route(ParcelCount(3)), Route.VAN)
        self.assertEqual(standard_route(ParcelCount(4)), Route.FREIGHT)

    def test_success_reserves_capacity(self) -> None:
        store = InMemoryCapacity({Route.VAN: 5})
        result = allocate(ParcelCount(2), store)
        self.assertEqual((result.route, result.remaining), (Route.VAN, 3))
        self.assertEqual(store.available, {Route.VAN: 3})

    def test_failed_reservation_does_not_mutate(self) -> None:
        store = InMemoryCapacity({Route.VAN: 1})
        with self.assertRaises(CapacityUnavailable):
            allocate(ParcelCount(2), store)
        self.assertEqual(store.available, {Route.VAN: 1})

    def test_missing_route_is_unavailable(self) -> None:
        with self.assertRaises(CapacityUnavailable):
            allocate(ParcelCount(1), InMemoryCapacity())

    def test_new_policy_needs_no_service_subclass(self) -> None:
        store = InMemoryCapacity({Route.VAN: 5, Route.FREIGHT: 20})
        result = allocate(ParcelCount(2), store, lambda count: Route.FREIGHT)
        self.assertEqual((result.route, result.remaining), (Route.FREIGHT, 18))
        self.assertEqual(store.available[Route.VAN], 5)

    def test_policy_failure_precedes_any_reservation(self) -> None:
        def reject(count: ParcelCount) -> Route:
            raise ValueError("No suitable route")
        store = InMemoryCapacity({Route.VAN: 5})
        with self.assertRaises(ValueError):
            allocate(ParcelCount(1), store, reject)
        self.assertEqual(store.available[Route.VAN], 5)

    def test_capacity_owns_initial_state(self) -> None:
        initial = {Route.VAN: 5}
        store = InMemoryCapacity(initial)
        initial[Route.VAN] = 0
        self.assertEqual(allocate(ParcelCount(2), store).remaining, 3)

    def test_invalid_policy_output_fails_before_reservation(self) -> None:
        store = InMemoryCapacity({Route.VAN: 5})
        with self.assertRaisesRegex(ValueError, "Routing policy"):
            allocate(ParcelCount(1), store, lambda count: "van")
        self.assertEqual(store.available, {Route.VAN: 5})

    def test_instances_do_not_share_defaults(self) -> None:
        first, second = InMemoryCapacity(), InMemoryCapacity()
        first.available[Route.VAN] = 7
        self.assertEqual(second.available, {})

    def test_capacity_rejects_invalid_configuration(self) -> None:
        for initial in ({Route.VAN: -1}, {Route.VAN: True}, {"van": 3}):
            with self.subTest(initial=initial), self.assertRaises(ValueError):
                InMemoryCapacity(initial)


class TransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.connection = create_database()
        self.addCleanup(self.connection.close)

    def test_both_records_commit(self) -> None:
        register_batch(self.connection, "a", "label-a")
        rows = self.connection.execute(
            "SELECT batches.id, labels.code FROM batches JOIN labels ON batches.id = labels.batch_id"
        ).fetchall()
        self.assertEqual(rows, [("a", "label-a")])
        self.assertFalse(self.connection.in_transaction)

    def test_second_write_failure_rolls_back_first_write(self) -> None:
        register_batch(self.connection, "a", "label-a")
        with self.assertRaises(sqlite3.IntegrityError):
            register_batch(self.connection, "b", "label-a")
        self.assertEqual(self.connection.execute("SELECT id FROM batches").fetchall(), [("a",)])
        self.assertFalse(self.connection.in_transaction)

    def test_first_write_failure_leaves_existing_data_intact(self) -> None:
        register_batch(self.connection, "a", "label-a")
        with self.assertRaises(sqlite3.IntegrityError):
            register_batch(self.connection, "a", "label-b")
        self.assertEqual(self.connection.execute("SELECT code FROM labels").fetchall(), [("label-a",)])

    def test_connection_is_reusable_after_failure(self) -> None:
        register_batch(self.connection, "a", "label-a")
        with self.assertRaises(sqlite3.IntegrityError):
            register_batch(self.connection, "b", "label-a")
        register_batch(self.connection, "b", "label-b")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM batches").fetchone(), (2,))

    def test_does_not_take_over_callers_transaction(self) -> None:
        self.connection.execute("BEGIN")
        self.connection.execute("INSERT INTO batches(id) VALUES ('pending')")
        with self.assertRaises(RuntimeError):
            register_batch(self.connection, "a", "label-a")
        self.assertTrue(self.connection.in_transaction)
        self.assertEqual(self.connection.execute("SELECT id FROM batches").fetchall(), [("pending",)])

    def test_blank_identifiers_fail_before_writes(self) -> None:
        for batch, label in ((" ", "label"), ("batch", "")):
            with self.subTest(batch=batch, label=label), self.assertRaises(ValueError):
                register_batch(self.connection, batch, label)
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM batches").fetchone(), (0,))


if __name__ == "__main__":
    unittest.main()
