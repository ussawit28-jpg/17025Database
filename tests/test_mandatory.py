from scraper.mandatory import key_tis, parse_csv, tis_number, tis_part


def test_tis_number():
    assert tis_number("11") == "11"
    assert tis_number("มอก. 11 เล่ม 1-2553") == "11"
    assert tis_number("มอก.๒๔๓๓-๒๕๕๕") == "2433"
    assert tis_number("TIS 11 Part 1-2553 (2010)") == "11"
    assert tis_number("มอก. 60335 เล่ม 2(40)-2565") == "60335"
    assert tis_number("011") == "11"
    assert tis_number("มอก. 11 และ 12") is None
    assert tis_number("ISO 9001") is None
    assert tis_number("") is None


def test_tis_part():
    assert tis_part("มอก. 17-2561") is None
    assert tis_part("มอก.2433-2555") is None
    assert tis_part("11") is None
    assert tis_part("มอก.655 เล่ม 1-2553") == "1"
    assert tis_part("มอก.60335 เล่ม 2(13)-2564") == "2.13"
    assert tis_part("มอก.866 เล่ม 30(101)-2561") == "30.101"
    assert tis_part("TIS 11 Part 101-2559 (2016)") == "101"
    assert tis_part("11-1") == "1"
    assert key_tis("TIS 60335-2(13)") == ("60335", "2.13")
    assert key_tis("TIS 11") == ("11", None)
    assert key_tis("IEC 60335-1") is None


def test_parse_csv():
    text = ("﻿เลข มอก.,ชื่อมาตรฐาน,หมายเหตุ\n"
            "มอก. 11-2553,สายไฟฟ้า,\n"
            ",ไม่มีเลข,\n"
            "abc,,\n"
            ",,\n"
            "11 เล่ม 2,สายไฟฟ้า เล่ม 2,ซ้ำ\n"
            "2433,,\n")
    r = parse_csv(text)
    assert [(i["number"], i["part"]) for i in r["items"]] == [("11", None), ("11", "2"), ("2433", None)]
    assert [(p["row"], p["problem"]) for p in r["problems"]] == [
        (3, "ไม่มีเลข มอก."),
        (4, "รูปแบบเลข มอก. ไม่ถูกต้อง"),
    ]
    dup = parse_csv("มอก. 655 เล่ม 1-2553\n655 เล่ม 1\n655 เล่ม 2\n")
    assert [(p["row"], p["problem"]) for p in dup["problems"]] == [(2, "มอก. 655 เล่ม 1 ซ้ำกับแถว 1")]


def test_parse_csv_columns_by_header():
    # คอลัมน์ "หมวด" แทรกก่อน "หมายเหตุ" — ต้องอ่านตามชื่อหัวตาราง ไม่ใช่ตำแหน่ง
    text = "เลข มอก.,ชื่อมาตรฐาน,หมวด,หมายเหตุ\nมอก.78-2549,ผงซักฟอก,เคมี,ทดลอง\n24,เหล็ก,,\n"
    r = parse_csv(text)
    assert [(i["number"], i["name"], i["category"], i["note"]) for i in r["items"]] == [
        ("78", "ผงซักฟอก", "เคมี", "ทดลอง"), ("24", "เหล็ก", "", "")]
    # สลับลำดับคอลัมน์ได้
    r = parse_csv("หมวด,หมายเหตุ,เลข มอก.,ชื่อมาตรฐาน\nเคมี,,มอก. 78,ผงซักฟอก\n")
    assert [(i["number"], i["name"], i["category"]) for i in r["items"]] == [("78", "ผงซักฟอก", "เคมี")]
    # หัวตารางแบบเดิม 3 คอลัมน์ไม่มีหมวด
    r = parse_csv("เลข มอก.,ชื่อมาตรฐาน,หมายเหตุ\n11,สายไฟ,ดู\n")
    assert [(i["name"], i["category"], i["note"]) for i in r["items"]] == [("สายไฟ", "", "ดู")]
