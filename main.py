import json
import math
import os
import sys
import tempfile
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Optional


APP_NAME = "Inventory Management System"
VERSION = "0.4.7 (PYLOGX-3 revised)"
DATA_DIR = Path.home() / APP_NAME
INVENTORY_FILE = DATA_DIR / "inventory.json"
TRANSACTIONS_FILE = DATA_DIR / "transactions.txt"

FOREGROUND_COLOURS = {
    "black": 30,
    "red": 31,
    "green": 32,
    "yellow": 33,
    "blue": 34,
    "magenta": 35,
    "cyan": 36,
    "white": 37,
    "grey": 90,
}
STYLES = {"normal": 0, "bright": 1, "dim": 2}


class InventoryError(Exception):
    """Raised when inventory data is invalid."""


def printc(
    text: str,
    kind: str = "",
    fore: str = "white",
    back: Optional[str] = None,
    style: str = "normal",
    end: str = "\n",
) -> None:
    if kind == "error":
        fore, style = "red", "bright"
    elif kind == "success":
        fore, style = "green", "bright"
    elif kind == "title":
        fore, style = "cyan", "bright"
    elif kind == "caption":
        fore, style = "grey", "normal"

    use_colour = (
        sys.stdout.isatty()
        and os.name != "nt"
        and "NO_COLOUR" not in os.environ
    )
    if not use_colour:
        print(text, end=end)
        return

    codes = [STYLES.get(style, 0),
             FOREGROUND_COLOURS.get(fore, 37)]
    if back in FOREGROUND_COLOURS:
        codes.append(FOREGROUND_COLOURS[back] + 10)
    print(f"\033[{';'.join(map(str,codes))}m{text}\033[0m", end=end)
def clear_screen() -> None:
    if os.name == "nt":
        os.system("cls")
    else:
        print("\033[H\033[2J", end="", flush=True)


def app_text(state: str, animate: bool = False) -> None:
    if state == "Welcome":
        lines = [
            "***************************************************************",
            "*      Welcome to Inventory System                           *",
            "*           Management System                                *",
            "***************************************************************",
        ]
    elif state == "Exit":
        lines = [
            "***************************************************************",
            "*                  Developed by -                            *",
            "*                  Steven and Pratham Raj                         *",
            "***************************************************************",
        ]
    else:
        return

    print()
    for line in lines:
        printc(line, fore="yellow", style="bright")
        if animate:
            time.sleep(0.1)


def menu(title: str, choices: list[tuple[str, str]]) -> str:
    print(f"\n{title}")
    for number, (label, _) in enumerate(choices, start=1):
        print(f"   {number}. {label}")

    while True:
        raw_choice = input("Select an option: ").strip()
        print("DEBUG INPUT:",
              repr(raw_choice))
        try:
            selected = int(raw_choice)
        except ValueError:
            printc("Please enter a valid option number.", kind="error")
            continue

        if 1 <= selected <= len(choices):
            value = choices[selected - 1][1]
            clear_screen()
            app_text("Welcome")
            return value

        printc(
            f"Please select a number from 1 to {len(choices)}.",
            kind="error",
        )

def pause() -> None:
    input("\nPress Enter to continue...")


def read_item_name(prompt: str, allow_blank: bool = True) -> Optional[str]:
    while True:
        name = " ".join(input(prompt).split())
        if not name:
            if allow_blank:
                return None
            printc("Item name cannot be blank.", kind="error")
            continue
        if not name.isprintable():
            printc("Item name contains unsupported characters.", kind="error")
        else:
            return name

def read_integer(prompt: str, minimum: int) -> int:
    while True:
        raw_value = input(prompt).strip()
        try:
            value = int(raw_value)
        except ValueError:
            printc("Please enter a whole number.", kind="error")
            continue

        if value < minimum:
            printc(f"Value must be at least {minimum}.", kind="error")
            continue
        return value
def read_price(prompt: str, optional: bool = False) -> Optional[float]:
    while True:
        raw_price = input(prompt).strip()
        if optional and not raw_price:
            return None

        try:
            amount = Decimal(raw_price)
        except (InvalidOperation, ValueError):
            printc("Please enter a valid price.", kind="error")
            continue

        if not amount.is_finite() or amount < 0:
            printc("Price must be a non-negative number.", kind="error")
            continue

        try:
            price = float(amount)
        except (OverflowError, ValueError):
            printc("Price is too large.", kind="error")
            continue
        return 0.0 if amount == 0 else price

def format_money(value: Any) -> str:
    amount = value if isinstance(value, Decimal) else Decimal(str(value))
    return f"{amount:.2f}"


def find_item(
    inventory: dict[str, dict[str, Any]], name: str
) -> Optional[str]:
    matching_name = name.casefold()
    for existing_name in inventory:
        if existing_name.casefold() == matching_name:
            return existing_name
    return None

def validate_inventory(data: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(data, dict):
        raise InventoryError("Inventory data must be a JSON object.")

    seen_names: set[str] = set()
    for item, details in data.items():
        if (
            not isinstance(item, str)
            or not item.strip()
            or not item.isprintable()
            or item != " ".join(item.split())
        ):
            raise InventoryError(
                "Inventory contains an invalid item name or inconsistent spacing."
            )

        folded_name = item.casefold()
        if folded_name in seen_names:
            raise InventoryError(
                f"Inventory contains duplicate item names for '{item}'."
            )
        seen_names.add(folded_name)

        if not isinstance(details, dict):
            raise InventoryError(
                f"Details for '{item}' must be a JSON object."
            )

        quantity = details.get("quantity")
        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity < 0
        ):
            raise InventoryError(
                f"Quantity for '{item}' must be a non-negative whole number."
            )

        price = details.get("price")
        if (
            isinstance(price, bool)
            or not isinstance(price, (int, float))
            or not math.isfinite(price)
            or price < 0
        ):
            raise InventoryError(
                f"Price for '{item}' must be a non-negative number."
            )
        try:
            numeric_price = float(price)
        except (OverflowError, ValueError):
            raise InventoryError(
                f"Price for '{item}' is too large."
            ) from None

        if not math.isfinite(numeric_price) or numeric_price < 0:
            raise InventoryError(
                f"Price for '{item}' must be finite and non-negative."
            )
        return data
def read_price(prompt: str, optional: bool = False) -> Optional[float]:
    while True:
        raw_price = input(prompt).strip()
        if optional and not raw_price:
            return None

        try:
            amount = Decimal(raw_price)
        except (InvalidOperation, ValueError):
            printc("Please enter a valid price, such as 12.50.", kind="error")
            continue

        if not amount.is_finite() or amount < 0:
            printc("Price must be a finite, non-negative number.", kind="error")
            continue

        try:
            price = float(amount)
        except (OverflowError, ValueError):
            printc("Price is too large.", kind="error")
            continue

        if not math.isfinite(price):
            printc("Price is too large.", kind="error")
            continue

        return 0.0 if amount == 0 else price


def save_inventory(inventory: dict[str, dict[str, Any]]) -> None:
    temporary_path: Optional[Path] = None
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=DATA_DIR, delete=False
        ) as file:
            temporary_path = Path(file.name)
            json.dump(inventory, file, indent=2, ensure_ascii=False)
            file.write("\n")
        temporary_path.replace(INVENTORY_FILE)
    except OSError as exc:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise InventoryError(f"Unable to save inventory: {exc}") from exc

def ensure_data_files() -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not INVENTORY_FILE.exists():
            save_inventory({})
        if not TRANSACTIONS_FILE.exists():
            with TRANSACTIONS_FILE.open("a", encoding="utf-8"):
                pass
    except OSError as exc:
        raise InventoryError(f"Unable to prepare data files: {exc}") from exc
    

def reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object while rejecting duplicate keys."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise InventoryError(
                f"Inventory JSON contains a duplicate key: {key!r}"
            )
        result[key] = value
    return result

def load_inventory() -> dict[str,dict[str, Any]]:
    try:
        with INVENTORY_FILE.open("r", encoding="utf-8") as file:
            data = json.load(
                file,
                object_pairs_hook=reject_duplicate_json_keys,
            )
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as exc:
        raise InventoryError(
            f"Inventory file contains invalid JSON at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise InventoryError(
            f"Inventory file is not valid UTF-8 text: {INVENTORY_FILE}"
        ) from exc
    except OSError as exc:
        raise InventoryError(f"Unable to read inventory: {exc}") from exc

    return validate_inventory(data)
   


def save_inventory(inventory: dict[str, dict[str, Any]]) -> None:
    validate_inventory(inventory)
    temporary_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=INVENTORY_FILE.parent,
            prefix=f".{INVENTORY_FILE.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temporary_path = Path(file.name)
            json.dump(
                inventory,
                file,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary_path, INVENTORY_FILE)
    except (OSError, TypeError, ValueError) as exc:
        raise InventoryError(f"Unable to save inventory: {exc}") from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except OSError:
                pass

def record_transaction(description:str) -> None:
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        with TRANSACTIONS_FILE.open("a", encoding="utf-8") as file:
            file.write(f"{timestamp} - {description}\n")
            file.flush()
            os.fsync(file.fileno())
    except (OSError, UnicodeError) as exc:
        raise InventoryError(f"Unable to record transaction: {exc}") from exc

def commit_inventory(
    inventory: dict[str, dict[str, Any]],
    transaction_descriptions: list[str],
    success_message: str,
) -> None:
    save_inventory(inventory)

    log_error = None
    for description in transaction_descriptions:
        try:
            record_transaction(description)
        except InventoryError as exc:
            log_error = str(exc)
            break

    print(success_message)
    if log_error:
        printc(
            f"Warning: {log_error} "
            "The inventory was saved, but the "
            "transaction log may be incomplete.",
            kind="error",
        )

def view_inventory() -> None:
    printc("\nInventory >", kind="title")
    inventory = load_inventory()
    if not inventory:
        printc("Inventory is empty.", kind="caption")
        return

    for item, details in inventory.items():
        printc(f". {item}: ", fore="red", style="bright", end="")
        print(
            f"In Stock: {details['quantity']}, "
            f"price: {format_money(details['price'])} each."
        )

def sell_item() -> None:
    printc("\nSell Item >", kind="title")
    printc("(Leave Blank to Skip)", kind="caption")
    item_name = read_item_name("Enter Item Name: ")
    if item_name is None:
        return

    inventory = load_inventory()
    existing_name = find_item(inventory, item_name)
    if existing_name is None:
        printc("Item not found.", kind="error")
        return

    quantity = read_integer("Enter Quantity: ", minimum=1)
    item = existing_name
    details = inventory[item]
    old_quantity = details["quantity"]
    if quantity > old_quantity:
        printc("Insufficient stock.", kind="error")
        return

    unit_price = details["price"]
    total = Decimal(quantity) * Decimal(str(unit_price))
    new_quantity = old_quantity - quantity
    details["quantity"] = new_quantity

    description = (
        f"Sold: {quantity} {item}(s) | Stock: {old_quantity} -> {new_quantity} "
        f"| Unit price: {format_money(unit_price)} | "
        f"Total: {format_money(total)}"
    )
    commit_inventory(
        inventory,
        [description],
        f"{quantity} {item}(s) sold.",
    )

def add_item() -> None:
    printc("\nAdd Item > ", kind="title")
    printc("(Leave Blank to Skip)", kind="caption")
    item_name = read_item_name("Enter Item Name: ")
    if item_name is None:
        return

    inventory = load_inventory()
    existing_item = find_item(inventory, item_name)
    quantity = read_integer("Enter Quantity: ", minimum=1)

    if existing_item is not None:
        item = existing_item
        details = inventory[item]
        old_quantity = details["quantity"]
        new_quantity = old_quantity + quantity
        details["quantity"] = new_quantity
        price = details["price"]
        description = (
            f"Added: {quantity} {item}(s) | Stock: {old_quantity} -> {new_quantity} "
            f"| Unit price: {format_money(price)}"
        )
    else:
        item = item_name
        price = read_price("Enter Price per unit: ")
        inventory[item] = {"quantity": quantity, "price": price}
        description = (
            f"Added: {quantity} {item}(s) | Stock: 0 -> {quantity} | "
            f"Unit price: {format_money(price)}"
        )

    commit_inventory(
        inventory,
        [description],
        f"{quantity} {item}(s) added to the Inventory.",
    )

def update_item() -> None:
    printc("Leave Blank to Skip", kind="caption")
    item_name = read_item_name("Enter Item Name: ")
    if item_name is None:
        return

    inventory = load_inventory()
    item = find_item(inventory, item_name)
    if item is None:
        printc(f"{item_name} not in Inventory.", kind="error")
        return

    new_quantity = read_integer("Enter New Quantity: ", minimum=0)
    new_price = read_price("Enter New Price (optional): ", optional=True)
    details = inventory[item]
    old_quantity = details["quantity"]
    old_price = details["price"]

    details["quantity"] = new_quantity
    if new_price is not None:
        details["price"] = new_price

    description = (
        f"Update: {item} | Quantity: {old_quantity} -> {new_quantity} | "
        f"Price: {format_money(old_price)} -> {format_money(details['price'])}"
    )
    commit_inventory(
        inventory,
        [description],
        f"{item} updated in Inventory.",
    )

def rename_item() -> None:
    printc("\nRename Item >",
           kind="title")
    printc("(Leave Blank to Skip)",
           kind="caption")
    item_name = read_item_name("Enter Item Old Name:")
    if item_name is None:
        return

    inventory = load_inventory()
    old_item = find_item(inventory, item_name)
    if old_item is None:
        printc(f"{item_name} not in Inventory.", kind="error")
        return

    new_item = read_item_name("Enter Item New Item:")
    if new_item is None:
        return

    existing_item = find_item(inventory, new_item)
    if existing_item is not None and existing_item != old_item:
        printc(f"{new_item} already exists in Inventory.", kind="error")
        return

    if new_item == old_item:
        printc("The item name is unchanged.", kind="caption")
        return

    inventory[new_item] = inventory.pop(old_item)
    commit_inventory(
        inventory,
        [f"Renamed: {old_item} -> {new_item}"],
        f"{old_item} renamed to {new_item}.",
    )

def remove_single_item() -> None:
    printc("\nRemove Single Item>", kind="title")
    printc("(Leave Blank to Skip)",kind="caption")
    item_name = read_item_name("Enter Item Name: ")
    if item_name is None:
        return
    
    inventory = load_inventory()
    item = find_item(inventory,
                     item_name)
    if item is None:
        printc(f"{item_name} not in Inventory.", kind="error")
        return

    details = inventory[item]
    description = (
        f"Removed:\n"
        f"{details['quantity']} {item}(s) |\n"
        f"Unit price:\n"
        f"{format_money(details['price'])}"
    )
    del inventory[item]
    commit_inventory(inventory,
                     [description], f"{item} Removed.")

def select_items_to_remove(
    inventory: dict[str, dict[str, Any]],
) -> list[str]:
    items = list(inventory)
    if not items:
        printc("Inventory is empty.", kind="caption")
        return []

    printc("\nSelect items by number (for example: 1, 3, 5).")
    for number, item in enumerate(items, start=1):
        details = inventory[item]
        print(
            f" {number}. {item} | stock: {details['quantity']} | "
            f"Price: {format_money(details['price'])}"
        )

    selection = input("Enter item numbers: ").strip()
    if not selection:
        return []

    try:
        numbers = [int(value.strip()) for value in selection.split(",")]
    except ValueError:
        printc("Enter valid item numbers separated by commas.", kind="error")
        return []

    selected_items: list[str] = []
    for number in numbers:
        if number < 1 or number > len(items):
            printc(f"Item number {number} is out of range.", kind="error")
            return []
        item = items[number - 1]
        if item not in selected_items:
            selected_items.append(item)

    return selected_items

def remove_multiple_items() -> None:
    printc("\nRemove Multiple Items >", kind="title")
    inventory = load_inventory()
    selected_items = select_items_to_remove(inventory)
    if not selected_items:
        printc("No items Removed.",kind="caption")
        return

    descriptions = []
    for item in selected_items:
        details = inventory[item]
        descriptions.append(
            f"Removed:\n"
            f"{details['quantity']} {item}(s) |\n"
            f"Unit price: {format_money(details['price'])}"
        )
        del inventory[item]

    commit_inventory(
        inventory,
        descriptions,
        f"{len(selected_items)} item(s) removed.",
    )
def remove_item_menu() -> None:
    while True:
        choice = menu(
            "Remove Item",
            [
                (" Remove Single Item", "RemoveSingleItem"),
                (" Remove Multiple Items", "RemoveMultipleItems"),
                (" < Back", "Back"),
            ],
        )
        if choice == "Back":
            return

        try:
            if choice == "RemoveSingleItem":
                remove_single_item()
            elif choice == "RemoveMultipleItems":
                remove_multiple_items()
        except InventoryError as exc:
            printc(str(exc), kind="error")
        pause()

def inventory_menu() -> None:
    actions = {
        "ViewInventory": view_inventory,
        "SellItem": sell_item,
        "AddItem": add_item,
        "UpdateItem": update_item,
        "RenameItem": rename_item,
        "RemoveItem": remove_item_menu,
    }
    choices = [
        (" View Inventory", "ViewInventory"),
        (" Sell Item", "SellItem"),
        (" Add Item", "AddItem"),
        (" Update Item", "UpdateItem"),
        (" Rename Item", "RenameItem"),
        (" Remove Item", "RemoveItem"),
        (" < Back", "Back"),
    ]

    while True:
        choice = menu("Inventory Menu", choices)
        if choice == "Back":
            return

        try:
            actions[choice]()
        except InventoryError as exc:
            printc(str(exc), kind="error")
        pause()
def show_about() -> None:
        printc("\\About > ", kind="title")
        print(f"{APP_NAME} version {VERSION}")
        print(f"Inventory file: {INVENTORY_FILE}")
        print(f"Transaction log: {TRANSACTIONS_FILE}")

def exit_app() -> None:
    app_text("Exit", animate=True)
    time.Sleep(1)

def main_menu() -> None:
    while True:
        choice = menu(
            "Main Menu",
            [
                (" Inventory",
                 "Inventory"),
                 (" About",
                  "About"),
                  ("< Exit", "Exit"),
            ]
        )
        if choice == "Inventory":
            inventory_menu()
            show_about()
            pause()
        elif choice == "Exit":
            exit_app()
            return
def main() -> int:
    try:
        ensure_data_files()
        load_inventory()
        app_text("Welcome",
                 animate=True)
        main_menu()
    except InventoryError as exc:
        printc(str(exc),
               kind="error")
        return 1
    return 0
if __name__ == "__main__":
    raise SystemExit(main())