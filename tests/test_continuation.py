from scraper.scope_pdf import Row, assemble, continues_previous, is_numbered_doc, strip_cont


def test_strip_cont():
    assert strip_cont("(toys) ((cont.))") == "(toys)"
    assert strip_cont("คอนกรีต (ต่อ) (Concrete (cont.))") == "คอนกรีต (Concrete)"
    assert strip_cont("1. ของเล่น (ต่อ)") == "1. ของเล่น"


def test_continues_previous_rules():
    # วงเล็บยังไม่ปิด
    assert continues_previous("1. หม้อแปลง (Power", "transformers)", False)
    # ภาษาอังกฤษตัวพิมพ์เล็ก
    assert continues_previous("11. Household and similar", "appliances and ice-makers", False)
    # บรรทัดก่อนจบด้วยคำเชื่อม
    assert continues_previous("1. Iron and steel and", "Weld test coupon", False)
    # ส่วนท้ายชื่อที่พิมพ์ซ้ำต้นหน้าพร้อม (ต่อ)
    assert continues_previous("19. ภาชนะพลาสติกบรรจุ", "สำหรับการอุ่น (ต่อ)", True)
    # ขึ้นต้นด้วยลำดับข้อ = รายการใหม่เสมอ
    assert not continues_previous("1. A (B", "2. C", True, True)
    # หัวข้อย่อยแบบ bullet = รายการใหม่
    assert not continues_previous("1. น้ำตาลทราย\n(sugars)", "• น้ำตาลทรายขาว (ต่อ)", True)
    # ไม่ติดกัน และไม่มีสัญญาณอื่น = รายการใหม่
    assert not continues_previous("1. เหล็ก\n(Steel)", "เหล็กกล้า", False, True)
    # ไฟล์ที่ทุกรายการมีลำดับข้อ พิมพ์ชื่อบรรทัดละแถว
    assert continues_previous("27. เหล็กกล้าคาร์บอนรีดเย็น", "แผ่นม้วน แผ่นแถบ", True, True)


def test_is_numbered_doc():
    assert is_numbered_doc([("1. A", False), ("b", True), ("2. C", False), ("3. D", False)])
    assert not is_numbered_doc([("1. A", False), ("B", False), ("C", False), ("2. D", False)])


def _row(page, top, cells, first_cont=False):
    r = Row(page, top, top + 10, cells)
    r.first_cont = first_cont
    return r


def test_assemble_overflow_updates_whole_block():
    rows = [
        _row(1, 0, ["สาขาโยธา", "", ""]),
        _row(1, 10, ["2. เหล็กกล้าคาร์บอน", "- แรงดึง", "- ISO 6892-1"]),
        _row(1, 20, ["drawing qualities)", "- ความแข็ง", "- ISO 6508-1"], first_cont=True),
        _row(1, 30, ["3. เหล็กกล้าทรงแบน", "- แรงดึง", "- ISO 6892-1"]),
    ]
    items = assemble(rows, "testing")
    assert [i["product"] for i in items] == [
        "2. เหล็กกล้าคาร์บอน\ndrawing qualities)",
        "2. เหล็กกล้าคาร์บอน\ndrawing qualities)",
        "3. เหล็กกล้าทรงแบน",
    ]


def test_assemble_numbered_line_never_merged():
    rows = [
        _row(1, 10, ["1. A (B", "- x", "- ISO 1"]),
        _row(1, 20, ["2. C", "- y", "- ISO 2"], first_cont=True),
    ]
    assert [i["product"] for i in assemble(rows, "testing")] == ["1. A (B", "2. C"]
