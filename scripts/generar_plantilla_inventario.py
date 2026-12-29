#!/usr/bin/env python3
"""Genera la plantilla Excel para el levantamiento de catálogo/inventario TorniAlum.

Uso:
    python scripts/generar_plantilla_inventario.py

Requiere: openpyxl y pillow.
El archivo de salida queda en:
    plantillas/Plantilla_Inventario_TorniAlum.xlsx
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image as XLImage
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "plantillas" / "Plantilla_Inventario_TorniAlum.xlsx"
LOGO = ROOT / "logotipo" / "LogoTornialum.jpg"

MAX_ROW = 501
MAX_CAT_ROW = 200

BRAND_BLUE = "0348AA"
BRAND_DARK = "022E6B"
BRAND_TEXT = "111111"
INPUT_FILL_COLOR = "FFF9E3"
FORMULA_FILL_COLOR = "EEF1F6"
HEADER_BLUE = "0348AA"
GREEN_FILL = "E3F4E8"
GREEN_TEXT = "146C2E"
RED_FILL = "FDE8E8"
RED_TEXT = "A61B1B"
AMBER_FILL = "FFF4D6"
AMBER_TEXT = "8A5A00"
BORDER_COLOR = "D5DBE5"

THIN = Side(style="thin", color=BORDER_COLOR)
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEADER_BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=Side(style="medium", color=BRAND_DARK))

INPUT_FILL = PatternFill("solid", fgColor=INPUT_FILL_COLOR)
FORMULA_FILL = PatternFill("solid", fgColor=FORMULA_FILL_COLOR)
HEADER_FILL = PatternFill("solid", fgColor=HEADER_BLUE)
WHITE_FILL = PatternFill("solid", fgColor="FFFFFF")

FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_BODY = Font(name="Calibri", size=10, color=BRAND_TEXT)
FONT_BODY_BOLD = Font(name="Calibri", size=10, bold=True, color=BRAND_TEXT)
FONT_SMALL = Font(name="Calibri", size=9, color="555555")
FONT_TITLE = Font(name="Calibri", size=20, bold=True, color=BRAND_BLUE)
FONT_SUBTITLE = Font(name="Calibri", size=11, color="555555")
FONT_SECTION = Font(name="Calibri", size=12, bold=True, color=BRAND_DARK)

CURRENCY_FMT = '"Q"#,##0.00'
QTY_FMT = "#,##0.##"
PERCENT_FMT = "0.0%"

# (encabezado, ancho, tipo, formato, ayuda)
# tipo: input, auto
COLUMNS = [
    ("Código de producto *", 16, "input", "@", "Único, en MAYÚSCULAS y sin espacios. Máximo 20 caracteres. Ej.: AG-001, CH-002."),
    ("Nombre del producto *", 34, "input", "@", "Nombre comercial claro y completo del producto."),
    ("Categoría *", 24, "input", "@", "Seleccione de la lista. Si falta una categoría, agréguela primero en la hoja Categorías."),
    ("Descripción corta", 30, "input", "@", "Opcional. Si se deja vacío, el sistema usará el nombre del producto."),
    ("Unidad base", 12, "input", "@", "Siempre Unidad. Si se deja vacío, el sistema asumirá Unidad."),
    ("Costo actual unitario (Q) *", 15, "input", CURRENCY_FMT, "Costo por Unidad (unidad base), sin IVA. Se usa para valorizar el inventario inicial."),
    ("Activo (Sí/No)", 11, "input", "@", "Sí por defecto. Si se deja vacío, el sistema asumirá Sí."),
    ("Stock inicial / ingreso Tienda (Unidad)", 16, "input", QTY_FMT, "Cantidad inicial en Tienda - T expresada en unidades base (Unidad)."),
    ("Stock inicial / ingreso Tienda norte (Unidad)", 18, "input", QTY_FMT, "Cantidad inicial en Tienda norte - T expresada en unidades base (Unidad)."),
    ("Stock inicial total (Unidad) [auto]", 15, "auto", QTY_FMT, "Suma automática de Tienda + Tienda norte."),
    ("Stock mínimo Tienda (Unidad)", 15, "input", QTY_FMT, "Nivel mínimo de reposición en Tienda - T, en unidades base."),
    ("Stock mínimo Tienda norte (Unidad)", 17, "input", QTY_FMT, "Nivel mínimo de reposición en Tienda norte - T, en unidades base."),
    ("Unidad - Precio Minorista (Q) *", 17, "input", CURRENCY_FMT, "Precio de venta por Unidad en lista Minorista. Precio final sin IVA."),
    ("Unidad - Precio Mayorista (Q) *", 17, "input", CURRENCY_FMT, "Precio de venta por Unidad en lista Mayorista. Precio final sin IVA."),
    ("Media docena - ¿Aplica? (Sí/No)", 15, "input", "@", "Marque Sí solo si el producto se vende por Media docena (6 unidades)."),
    ("Media docena - Precio Minorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Media docena aplica. Precio por media docena, no por unidad."),
    ("Media docena - Precio Mayorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Media docena aplica. Precio por media docena, no por unidad."),
    ("Docena - ¿Aplica? (Sí/No)", 13, "input", "@", "Marque Sí solo si el producto se vende por Docena (12 unidades)."),
    ("Docena - Precio Minorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Docena aplica. Precio por docena, no por unidad."),
    ("Docena - Precio Mayorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Docena aplica. Precio por docena, no por unidad."),
    ("Medio ciento - ¿Aplica? (Sí/No)", 15, "input", "@", "Marque Sí solo si el producto se vende por Medio ciento (50 unidades)."),
    ("Medio ciento - Precio Minorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Medio ciento aplica. Precio por medio ciento."),
    ("Medio ciento - Precio Mayorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Medio ciento aplica. Precio por medio ciento."),
    ("Ciento - ¿Aplica? (Sí/No)", 13, "input", "@", "Marque Sí solo si el producto se vende por Ciento (100 unidades)."),
    ("Ciento - Precio Minorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Ciento aplica. Precio por ciento."),
    ("Ciento - Precio Mayorista (Q)", 17, "input", CURRENCY_FMT, "Obligatorio si Ciento aplica. Precio por ciento."),
    ("Valor inventario inicial al costo (Q) [auto]", 18, "auto", CURRENCY_FMT, "Stock inicial total × Costo actual unitario."),
    ("Ingreso potencial Minorista por Unidad (Q) [auto]", 19, "auto", CURRENCY_FMT, "Stock inicial total × Precio Minorista de Unidad. Referencial."),
    ("Ingreso potencial Mayorista por Unidad (Q) [auto]", 19, "auto", CURRENCY_FMT, "Stock inicial total × Precio Mayorista de Unidad. Referencial."),
    ("Margen bruto unitario Minorista (Q) [auto]", 18, "auto", CURRENCY_FMT, "Precio Minorista de Unidad − Costo actual unitario."),
    ("Margen bruto unitario Minorista (%) [auto]", 17, "auto", PERCENT_FMT, "Margen bruto unitario Minorista sobre el precio de venta."),
    ("Estado validación [auto]", 14, "auto", "@", "OK si la fila está lista; REVISAR si falta o hay un error."),
    ("Detalle validación [auto]", 46, "auto", "@", "Explicación de los campos que deben corregirse."),
]
COL_INDEX = {col[0]: i + 1 for i, col in enumerate(COLUMNS)}
COL_LETTER = {i + 1: get_column_letter(i + 1) for i in range(len(COLUMNS))}

C_CODE = "A"
C_NAME = "B"
C_CAT = "C"
C_DESC = "D"
C_UOM = "E"
C_COST = "F"
C_ACTIVE = "G"
C_STOCK_T = "H"
C_STOCK_N = "I"
C_STOCK_TOTAL = "J"
C_MIN_T = "K"
C_MIN_N = "L"
C_P_UNIT_MIN = "M"
C_P_UNIT_MAY = "N"
C_APPLY_6 = "O"
C_P_6_MIN = "P"
C_P_6_MAY = "Q"
C_APPLY_12 = "R"
C_P_12_MIN = "S"
C_P_12_MAY = "T"
C_APPLY_50 = "U"
C_P_50_MIN = "V"
C_P_50_MAY = "W"
C_APPLY_100 = "X"
C_P_100_MIN = "Y"
C_P_100_MAY = "Z"
C_VAL_COST = "AA"
C_REV_MIN = "AB"
C_REV_MAY = "AC"
C_MARGIN = "AD"
C_MARGIN_PCT = "AE"
C_STATE = "AF"
C_DETAIL = "AG"

EXISTING_CATEGORIES = [
    (
        "Herrajes",
        "Agarraderos, bisagras, herrajes y accesorios metálicos.",
    ),
    (
        "Cerraduras y Chapas",
        "Chapas, pomos, cerraduras y similares.",
    ),
    (
        "Tornillería",
        "Tornillos, tuercas, arandelas y fijaciones.",
    ),
    (
        "Aluminios y Metales",
        "Perfiles, láminas, tubos y derivados de aluminio o metal.",
    ),
]

EJEMPLO_ROWS = [
    {
        C_CODE: "AG-001",
        C_NAME: "Agarrador de acero inoxidable 20 cm",
        C_CAT: "Herrajes",
        C_DESC: "Agarrador de acero inoxidable de 20 cm para puertas y ventanas.",
        C_UOM: "Unidad",
        C_COST: 45,
        C_ACTIVE: "Sí",
        C_STOCK_T: 50,
        C_STOCK_N: 25,
        C_MIN_T: 10,
        C_MIN_N: 5,
        C_P_UNIT_MIN: 85,
        C_P_UNIT_MAY: 72,
        C_APPLY_6: "Sí",
        C_P_6_MIN: 480,
        C_P_6_MAY: 410,
        C_APPLY_12: "Sí",
        C_P_12_MIN: 930,
        C_P_12_MAY: 800,
        C_APPLY_50: "Sí",
        C_P_50_MIN: 3800,
        C_P_50_MAY: 3300,
        C_APPLY_100: "Sí",
        C_P_100_MIN: 7400,
        C_P_100_MAY: 6400,
    },
    {
        C_CODE: "CH-001",
        C_NAME: "Chapa de seguridad de sobreponer",
        C_CAT: "Cerraduras y Chapas",
        C_DESC: "Chapa de seguridad de sobreponer para puerta principal.",
        C_UOM: "Unidad",
        C_COST: 110,
        C_ACTIVE: "Sí",
        C_STOCK_T: 50,
        C_STOCK_N: 25,
        C_MIN_T: 10,
        C_MIN_N: 5,
        C_P_UNIT_MIN: 190,
        C_P_UNIT_MAY: 162,
        C_APPLY_12: "Sí",
        C_P_12_MIN: 2100,
        C_P_12_MAY: 1800,
        C_APPLY_100: "Sí",
        C_P_100_MIN: 17000,
        C_P_100_MAY: 14500,
    },
    {
        C_CODE: "TO-001",
        C_NAME: 'Tornillo autoperforante 1" (caja 100)',
        C_CAT: "Tornillería",
        C_DESC: "Tornillo autoperforante de 1 pulgada, caja de 100 unidades.",
        C_UOM: "Unidad",
        C_COST: 18,
        C_ACTIVE: "Sí",
        C_STOCK_T: 50,
        C_STOCK_N: 25,
        C_MIN_T: 10,
        C_MIN_N: 5,
        C_P_UNIT_MIN: 32,
        C_P_UNIT_MAY: 27,
        C_APPLY_12: "Sí",
        C_P_12_MIN: 360,
        C_P_12_MAY: 305,
        C_APPLY_100: "Sí",
        C_P_100_MIN: 2800,
        C_P_100_MAY: 2400,
    },
]


def style_header(ws, headers, widths, row=1):
    for idx, (title, width) in enumerate(zip(headers, widths), start=1):
        cell = ws.cell(row=row, column=idx, value=title)
        cell.fill = HEADER_FILL
        cell.font = FONT_HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = HEADER_BORDER
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[row].height = 52


def add_title_block(ws, title, subtitle, start_col=1, end_col=8, with_logo=True):
    if with_logo and LOGO.exists():
        img = XLImage(str(LOGO))
        img.width = 96
        img.height = 96
        ws.add_image(img, "B2")
    ws.merge_cells(start_row=2, start_column=start_col, end_row=4, end_column=end_col)
    cell = ws.cell(row=2, column=start_col, value=title)
    cell.font = FONT_TITLE
    cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 28
    ws.row_dimensions[3].height = 22
    ws.row_dimensions[4].height = 22
    ws.merge_cells(start_row=5, start_column=start_col, end_row=5, end_column=end_col)
    sub = ws.cell(row=5, column=start_col, value=subtitle)
    sub.font = FONT_SUBTITLE
    sub.alignment = Alignment(vertical="center", wrap_text=True)


def merged_text_row(ws, row, text, start_col=2, end_col=8, height=18, font=FONT_BODY, fill=None, bold=False):
    ws.merge_cells(start_row=row, start_column=start_col, end_row=row, end_column=end_col)
    cell = ws.cell(row=row, column=start_col, value=text)
    cell.font = font
    cell.alignment = Alignment(vertical="top", wrap_text=True)
    if bold:
        cell.font = FONT_BODY_BOLD
    if fill:
        cell.fill = fill
    ws.row_dimensions[row].height = height
    return cell


def section_title(ws, row, text, start_col=2, end_col=8):
    ws.merge_cells(start_row=row, start_column=start_col, end_row=row, end_column=end_col)
    cell = ws.cell(row=row, column=start_col, value=text)
    cell.font = FONT_SECTION
    cell.alignment = Alignment(vertical="center")
    cell.fill = PatternFill("solid", fgColor="E8EEF9")
    ws.row_dimensions[row].height = 24


def build_instrucciones(wb):
    ws = wb.active
    ws.title = "Instrucciones"
    ws.sheet_properties.tabColor = BRAND_BLUE
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 23
    ws.column_dimensions["D"].width = 23
    ws.column_dimensions["E"].width = 20
    ws.column_dimensions["F"].width = 20
    ws.column_dimensions["G"].width = 20
    ws.column_dimensions["H"].width = 20

    add_title_block(
        ws,
        "Plantilla de Productos, Precios e Inventario Inicial",
        "TorniAlum · Levantamiento de catálogo · Versión 1.0 · Diciembre 2026",
        start_col=3,
        end_col=8,
        with_logo=True,
    )

    row = 7
    section_title(ws, row, "1. ¿Para qué sirve esta plantilla?")
    row += 1
    merged_text_row(
        ws,
        row,
        "Esta plantilla permite que la empresa registre su catálogo actual de productos, precios, categorías y existencias iniciales "
        "de forma ordenada. La información se revisará y estandarizará antes de cargarla de forma masiva en TorniAlum ERP (ERPNext).",
        height=44,
    )

    row += 2
    section_title(ws, row, "2. Reglas de estandarización (importante)")
    rules = [
        "Moneda: Quetzales (GTQ). Los precios son finales y NO incluyen IVA (TorniAlum opera sin IVA).",
        "Una fila por producto/SKU en la hoja Productos. No crear una fila por presentación.",
        "Código: obligatorio, único, en MAYÚSCULAS y sin espacios (máximo 20 caracteres). Si el producto ya tiene código en el sistema, conservarlo.",
        "Categoría: obligatoria. Seleccionar de la lista. Si se necesita una categoría nueva, agregarla primero en la hoja Categorías (columna A) y luego seleccionarla. Todas las categorías propuestas serán revisadas y estandarizadas.",
        "Unidad base: siempre Unidad. Si se deja vacío, el sistema asumirá Unidad. No usar cajas, docenas ni metros como unidad base.",
        "Presentaciones: marcar Sí solo en las que apliquen. Si una presentación está en Sí, completar precio Minorista y Mayorista. Unidad siempre aplica. Si se deja vacío en las demás presentaciones, se interpreta como No.",
        "Equivalencias fijas: Unidad = 1; Media docena = 6; Docena = 12; Medio ciento = 50; Ciento = 100.",
        "Costo actual: costo por Unidad (unidad base), sin IVA. Se usa para valorizar el inventario inicial y calcular márgenes.",
        "Stock inicial y stock mínimo: siempre en unidades base (Unidad), por sucursal. Si no hay existencia o no aplica mínimo, dejar 0 o vacío.",
        "Activo: Sí por defecto. Si se deja vacío, el sistema asumirá Sí.",
        "No modificar encabezados, nombres de hojas, columnas ni las celdas grises [auto]. Sí se pueden agregar más filas en Productos.",
        "No dejar filas vacías entre productos. No copiar los ejemplos en la hoja Productos (los ejemplos están en la hoja Ejemplo).",
    ]
    for rule in rules:
        row += 1
        merged_text_row(ws, row, "•  " + rule, height=30)

    row += 2
    section_title(ws, row, "3. Hojas del archivo")
    row += 1
    header_row = row
    headers = [("Hoja", 2, 2), ("Qué contiene", 3, 5), ("Quién la llena", 6, 8)]
    for text, c1, c2 in headers:
        if c2 > c1:
            ws.merge_cells(start_row=header_row, start_column=c1, end_row=header_row, end_column=c2)
        cell = ws.cell(row=header_row, column=c1, value=text)
        cell.fill = HEADER_FILL
        cell.font = FONT_HEADER
        cell.alignment = Alignment(horizontal="left", vertical="center")
        cell.border = HEADER_BORDER
    ws.row_dimensions[header_row].height = 22
    sheets = [
        ("Productos", "Registro principal: una fila por producto con precios, stock inicial y mínimos.", "Empresa"),
        ("Categorías", "Categorías existentes y espacio para proponer nuevas categorías.", "Empresa / revisión TorniAlum"),
        ("Presentaciones", "Equivalencias estándar de presentaciones (solo consulta).", "No llenar"),
        ("Resumen", "Totales automáticos de productos, inventario e ingresos potenciales.", "No llenar"),
        ("Ejemplo", "Tres productos de ejemplo con la estructura correcta.", "No llenar / no copiar"),
        ("Listas", "Valores permitidos para las listas desplegables.", "No modificar"),
    ]
    for sheet, content, owner in sheets:
        row += 1
        ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=5)
        ws.merge_cells(start_row=row, start_column=6, end_row=row, end_column=8)
        for c, val in ((2, sheet), (3, content), (6, owner)):
            cell = ws.cell(row=row, column=c, value=val)
            cell.font = FONT_BODY_BOLD if c == 2 else FONT_BODY
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = BORDER
            cell.fill = WHITE_FILL
        ws.row_dimensions[row].height = 26

    row += 2
    section_title(ws, row, "4. Pasos para completar")
    steps = [
        "Guarde una copia del archivo con el nombre de su empresa y la fecha.",
        "Revise la hoja Categorías. Use las 4 categorías existentes o agregue las nuevas que necesite en filas vacías.",
        "En Productos, complete una fila por producto desde la fila 2. Llene solo las celdas amarillas; las grises se calculan solas.",
        "Verifique que la columna Estado validación de cada fila diga OK. Si dice REVISAR, lea Detalle validación y corrija.",
        "Revise la hoja Resumen para confirmar totales de inventario e ingreso potencial.",
        "Devuelva el archivo completo (no borre hojas ni encabezados) para revisión, estandarización y carga masiva.",
    ]
    for idx, step in enumerate(steps, start=1):
        row += 1
        merged_text_row(ws, row, f"{idx}.  {step}", height=24)

    row += 2
    section_title(ws, row, "5. Leyenda de colores")
    row += 1
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=4)
    cell = ws.cell(row=row, column=2, value="Celda amarilla: dato que llena la empresa")
    cell.fill = INPUT_FILL
    cell.font = FONT_BODY
    cell.alignment = Alignment(vertical="center")
    cell.border = BORDER
    ws.merge_cells(start_row=row, start_column=5, end_row=row, end_column=8)
    cell = ws.cell(row=row, column=5, value="Celda gris [auto]: fórmula automática, no modificar")
    cell.fill = FORMULA_FILL
    cell.font = FONT_BODY
    cell.alignment = Alignment(vertical="center")
    cell.border = BORDER
    ws.row_dimensions[row].height = 22

    row += 2
    section_title(ws, row, "6. Qué NO incluir en esta plantilla")
    no_items = [
        "Impuestos/IVA, descuentos, promociones ni precios por cliente.",
        "Lotes, series, fechas de vencimiento, códigos de barras ni proyectos.",
        "Datos contables, cuentas, proveedores ni clientes.",
        "Fotos ni catálogos adjuntos.",
    ]
    for item in no_items:
        row += 1
        merged_text_row(ws, row, "•  " + item, height=20)

    row += 2
    section_title(ws, row, "7. Devolución y revisión")
    row += 1
    merged_text_row(
        ws,
        row,
        "Los campos marcados con * son obligatorios. Cualquier duda sobre categorías, unidades o presentaciones debe consultarse antes de crear valores nuevos. "
        "Al recibir el archivo, TorniAlum revisará duplicados, categorías propuestas, precios y existencias, y luego realizará la carga masiva al sistema.",
        height=44,
    )

    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def add_product_validations(ws, end_row):
    # Código: advertencia de formato (no bloquea si el usuario decide continuar)
    dv_code = DataValidation(
        type="custom",
        formula1='AND(LEN(A2)<=20,ISERROR(FIND(" ",A2)),EXACT(A2,UPPER(A2)))',
        allow_blank=True,
        errorStyle="warning",
        showErrorMessage=True,
        showInputMessage=True,
        promptTitle="Código de producto",
        prompt="Único, en MAYÚSCULAS y sin espacios. Máximo 20 caracteres. Ej.: AG-001",
        errorTitle="Formato de código",
        error="Use mayúsculas y sin espacios (máximo 20 caracteres). Puede continuar, pero el código será revisado.",
    )
    ws.add_data_validation(dv_code)
    dv_code.add(f"A2:A{end_row}")

    # Categoría: lista dinámica desde la hoja Categorías
    dv_cat = DataValidation(
        type="list",
        formula1="CategoriasLista",
        allow_blank=True,
        showErrorMessage=True,
        showInputMessage=True,
        promptTitle="Categoría",
        prompt="Seleccione una categoría. Si falta, agréguela primero en la hoja Categorías.",
        errorTitle="Categoría no válida",
        error="Seleccione una categoría de la lista o agréguela primero en la hoja Categorías.",
    )
    ws.add_data_validation(dv_cat)
    dv_cat.add(f"C2:C{end_row}")

    # Unidad base: solo Unidad
    dv_uom = DataValidation(
        type="list",
        formula1="Listas!$D$2:$D$2",
        allow_blank=True,
        showErrorMessage=True,
        showInputMessage=True,
        promptTitle="Unidad base",
        prompt="Siempre Unidad. Si se deja vacío, se asumirá Unidad.",
        errorTitle="Unidad no válida",
        error="La unidad base estándar es Unidad. No use otras unidades.",
    )
    ws.add_data_validation(dv_uom)
    dv_uom.add(f"E2:E{end_row}")

    # Sí/No
    for col in (C_ACTIVE, C_APPLY_6, C_APPLY_12, C_APPLY_50, C_APPLY_100):
        dv_yn = DataValidation(
            type="list",
            formula1="Listas!$C$2:$C$3",
            allow_blank=True,
            showErrorMessage=True,
            showInputMessage=True,
            promptTitle="Seleccione Sí o No",
            prompt="Valores permitidos: Sí / No.",
            errorTitle="Valor no válido",
            error="Seleccione Sí o No.",
        )
        ws.add_data_validation(dv_yn)
        dv_yn.add(f"{col}2:{col}{end_row}")

    # Costo >= 0
    dv_cost = DataValidation(
        type="decimal",
        operator="greaterThanOrEqual",
        formula1="0",
        allow_blank=True,
        showErrorMessage=True,
        showInputMessage=True,
        promptTitle="Costo actual unitario",
        prompt="Costo por Unidad (unidad base), sin IVA. Debe ser mayor o igual a 0.",
        errorTitle="Costo no válido",
        error="Ingrese un número mayor o igual a 0.",
    )
    ws.add_data_validation(dv_cost)
    dv_cost.add(f"F2:F{end_row}")

    # Stock y mínimos >= 0
    dv_qty = DataValidation(
        type="decimal",
        operator="greaterThanOrEqual",
        formula1="0",
        allow_blank=True,
        showErrorMessage=True,
        showInputMessage=True,
        promptTitle="Cantidad en unidades base",
        prompt="Cantidad expresada en Unidad. Debe ser mayor o igual a 0.",
        errorTitle="Cantidad no válida",
        error="Ingrese un número mayor o igual a 0.",
    )
    ws.add_data_validation(dv_qty)
    for col in (C_STOCK_T, C_STOCK_N, C_MIN_T, C_MIN_N):
        dv_qty.add(f"{col}2:{col}{end_row}")

    # Precios > 0 (blancos permitidos donde no aplica)
    dv_price_req = DataValidation(
        type="decimal",
        operator="greaterThan",
        formula1="0",
        allow_blank=True,
        showErrorMessage=True,
        showInputMessage=True,
        promptTitle="Precio de venta (Q)",
        prompt="Precio final sin IVA, mayor a 0. Si la presentación no aplica, deje la celda vacía.",
        errorTitle="Precio no válido",
        error="Ingrese un precio mayor a 0 o deje vacío si la presentación no aplica.",
    )
    ws.add_data_validation(dv_price_req)
    for col in (C_P_UNIT_MIN, C_P_UNIT_MAY):
        dv_price_req.add(f"{col}2:{col}{end_row}")

    for col in (
        C_P_6_MIN,
        C_P_6_MAY,
        C_P_12_MIN,
        C_P_12_MAY,
        C_P_50_MIN,
        C_P_50_MAY,
        C_P_100_MIN,
        C_P_100_MAY,
    ):
        dv_price = DataValidation(
            type="decimal",
            operator="greaterThan",
            formula1="0",
            allow_blank=True,
            showErrorMessage=True,
            showInputMessage=True,
            promptTitle="Precio de presentación (Q)",
            prompt="Precio por la presentación completa, sin IVA. Obligatorio si la presentación aplica.",
            errorTitle="Precio no válido",
            error="Ingrese un precio mayor a 0 o deje vacío si la presentación no aplica.",
        )
        ws.add_data_validation(dv_price)
        dv_price.add(f"{col}2:{col}{end_row}")


def add_product_conditional_formatting(ws, end_row):
    missing_fill = PatternFill("solid", fgColor=RED_FILL)
    missing_font = Font(color=RED_TEXT)
    dup_fill = PatternFill("solid", fgColor="FCE4D6")
    ok_fill = PatternFill("solid", fgColor=GREEN_FILL)
    ok_font = Font(color=GREEN_TEXT, bold=True)
    revise_fill = PatternFill("solid", fgColor=RED_FILL)
    revise_font = Font(color=RED_TEXT, bold=True)

    # Campos obligatorios vacíos cuando la fila tiene algún dato
    for col in (C_CODE, C_NAME, C_CAT, C_COST, C_P_UNIT_MIN, C_P_UNIT_MAY):
        if col in (C_CODE, C_NAME):
            formula = f'AND(OR($A2<>"",$B2<>""),${col}2="")'
        else:
            formula = f'AND(OR($A2<>"",$B2<>""),${col}2="")'
        ws.conditional_formatting.add(
            f"{col}2:{col}{end_row}",
            FormulaRule(formula=[formula], fill=missing_fill, font=missing_font, stopIfTrue=False),
        )

    # Categoría inexistente (por si se pega texto sin usar la lista)
    ws.conditional_formatting.add(
        f"C2:C{end_row}",
        FormulaRule(
            formula=[f"AND($C2<>\"\",ISNA(MATCH($C2,'Categorías'!$A$2:$A${MAX_CAT_ROW},0)))"],
            fill=missing_fill,
            font=missing_font,
        ),
    )

    # Código duplicado
    ws.conditional_formatting.add(
        f"A2:A{end_row}",
        FormulaRule(
            formula=[f'AND($A2<>"",COUNTIF($A$2:$A${end_row},$A2)>1)'],
            fill=dup_fill,
            font=Font(color="9C2A00", bold=True),
        ),
    )

    # Precios faltantes en presentaciones activas
    presentation_rules = [
        (C_APPLY_6, C_P_6_MIN, C_P_6_MAY),
        (C_APPLY_12, C_P_12_MIN, C_P_12_MAY),
        (C_APPLY_50, C_P_50_MIN, C_P_50_MAY),
        (C_APPLY_100, C_P_100_MIN, C_P_100_MAY),
    ]
    for apply_col, p_min, p_may in presentation_rules:
        for col in (p_min, p_may):
            ws.conditional_formatting.add(
                f"{col}2:{col}{end_row}",
                FormulaRule(
                    formula=[f'AND(${apply_col}2="Sí",OR(${col}2="",${col}2<=0))'],
                    fill=missing_fill,
                    font=missing_font,
                ),
            )

    # Estado de validación
    ws.conditional_formatting.add(
        f"{C_STATE}2:{C_STATE}{end_row}",
        FormulaRule(formula=[f'${C_STATE}2="OK"'], fill=ok_fill, font=ok_font),
    )
    ws.conditional_formatting.add(
        f"{C_STATE}2:{C_STATE}{end_row}",
        FormulaRule(formula=[f'${C_STATE}2="REVISAR"'], fill=revise_fill, font=revise_font),
    )


def set_product_header_and_layout(ws, end_row, example=False):
    headers = [c[0] for c in COLUMNS]
    widths = [c[1] for c in COLUMNS]
    style_header(ws, headers, widths)

    # Colores de columnas y formatos base
    for row in range(2, end_row + 1):
        for idx, (header, width, kind, num_fmt, help_text) in enumerate(COLUMNS, start=1):
            col = get_column_letter(idx)
            cell = ws.cell(row=row, column=idx)
            cell.fill = INPUT_FILL if kind == "input" else FORMULA_FILL
            cell.font = FONT_BODY
            cell.border = BORDER
            cell.number_format = num_fmt
            if idx in (5, 7, 15, 18, 21, 24, 32):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif idx in (1, 2, 3, 4):
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=(idx == 4))
            elif idx == 33:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            else:
                cell.alignment = Alignment(horizontal="right", vertical="center")
    # Comentarios de ayuda en encabezados
    for idx, (header, width, kind, num_fmt, help_text) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=idx)
        if help_text:
            comment = Comment(help_text, "TorniAlum", width=330, height=130)
            cell.comment = comment

    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{end_row}"
    ws.sheet_view.showGridLines = False
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"


def set_product_formulas(ws, end_row):
    for r in range(2, end_row + 1):
        empty = f'AND(${C_CODE}{r}="",${C_NAME}{r}="")'
        ws[f"{C_STOCK_TOTAL}{r}"] = f'=IF({empty},"",SUM(${C_STOCK_T}{r},${C_STOCK_N}{r}))'
        ws[f"{C_VAL_COST}{r}"] = (
            f'=IF({empty},"",IF(OR(${C_COST}{r}="",${C_STOCK_TOTAL}{r}=""),"",'
            f'${C_STOCK_TOTAL}{r}*${C_COST}{r}))'
        )
        ws[f"{C_REV_MIN}{r}"] = (
            f'=IF({empty},"",IF(OR(${C_P_UNIT_MIN}{r}="",${C_STOCK_TOTAL}{r}=""),"",'
            f'${C_STOCK_TOTAL}{r}*${C_P_UNIT_MIN}{r}))'
        )
        ws[f"{C_REV_MAY}{r}"] = (
            f'=IF({empty},"",IF(OR(${C_P_UNIT_MAY}{r}="",${C_STOCK_TOTAL}{r}=""),"",'
            f'${C_STOCK_TOTAL}{r}*${C_P_UNIT_MAY}{r}))'
        )
        ws[f"{C_MARGIN}{r}"] = (
            f'=IF({empty},"",IF(OR(${C_P_UNIT_MIN}{r}="",${C_COST}{r}=""),"",'
            f'${C_P_UNIT_MIN}{r}-${C_COST}{r}))'
        )
        ws[f"{C_MARGIN_PCT}{r}"] = (
            f'=IF({empty},"",IF(OR(${C_P_UNIT_MIN}{r}="",${C_COST}{r}="",${C_P_UNIT_MIN}{r}<=0),"",'
            f'(${C_P_UNIT_MIN}{r}-${C_COST}{r})/${C_P_UNIT_MIN}{r}))'
        )

        detail_parts = [
            f'IF(${C_CODE}{r}="","Falta código; ","")',
            f'IF(${C_NAME}{r}="","Falta nombre; ","")',
            f'IF(${C_CAT}{r}="","Falta categoría; ","")',
            f'IF(AND(${C_UOM}{r}<>"",${C_UOM}{r}<>"Unidad"),"Unidad base inválida; ","")',
            f'IF(${C_COST}{r}="","Falta costo; ","")',
            f'IF(AND(${C_ACTIVE}{r}<>"",${C_ACTIVE}{r}<>"Sí",${C_ACTIVE}{r}<>"No"),"Activo debe ser Sí o No; ","")',
            f'IF(OR(${C_P_UNIT_MIN}{r}="",N(${C_P_UNIT_MIN}{r})<=0),"Falta precio Minorista Unidad; ","")',
            f'IF(OR(${C_P_UNIT_MAY}{r}="",N(${C_P_UNIT_MAY}{r})<=0),"Falta precio Mayorista Unidad; ","")',
            f'IF(AND(${C_APPLY_6}{r}="Sí",OR(${C_P_6_MIN}{r}="",N(${C_P_6_MIN}{r})<=0,${C_P_6_MAY}{r}="",N(${C_P_6_MAY}{r})<=0)),"Faltan precios Media docena; ","")',
            f'IF(AND(${C_APPLY_12}{r}="Sí",OR(${C_P_12_MIN}{r}="",N(${C_P_12_MIN}{r})<=0,${C_P_12_MAY}{r}="",N(${C_P_12_MAY}{r})<=0)),"Faltan precios Docena; ","")',
            f'IF(AND(${C_APPLY_50}{r}="Sí",OR(${C_P_50_MIN}{r}="",N(${C_P_50_MIN}{r})<=0,${C_P_50_MAY}{r}="",N(${C_P_50_MAY}{r})<=0)),"Faltan precios Medio ciento; ","")',
            f'IF(AND(${C_APPLY_100}{r}="Sí",OR(${C_P_100_MIN}{r}="",N(${C_P_100_MIN}{r})<=0,${C_P_100_MAY}{r}="",N(${C_P_100_MAY}{r})<=0)),"Faltan precios Ciento; ","")',
            f'IF(AND(${C_CAT}{r}<>"",ISNA(MATCH(${C_CAT}{r},\'Categorías\'!$A$2:$A${MAX_CAT_ROW},0))),"Categoría no registrada en hoja Categorías; ","")',
            f'IF(AND(${C_CODE}{r}<>"",COUNTIF(${C_CODE}$2:${C_CODE}${end_row},${C_CODE}{r})>1),"Código duplicado; ","")',
        ]
        detail_formula = f'=IF({empty},"",' + "&".join(detail_parts) + ")"
        ws[f"{C_DETAIL}{r}"] = detail_formula
        ws[f"{C_STATE}{r}"] = (
            f'=IF({empty},"",IF(${C_DETAIL}{r}="","OK","REVISAR"))'
        )


def build_productos(wb):
    ws = wb.create_sheet("Productos")
    ws.sheet_properties.tabColor = "2E7D32"
    end_row = MAX_ROW
    set_product_header_and_layout(ws, end_row)
    set_product_formulas(ws, end_row)
    add_product_validations(ws, end_row)
    add_product_conditional_formatting(ws, end_row)
    return ws


def build_ejemplo(wb):
    ws = wb.create_sheet("Ejemplo")
    ws.sheet_properties.tabColor = "7F8C8D"
    end_row = 4
    set_product_header_and_layout(ws, end_row, example=True)
    set_product_formulas(ws, end_row)
    add_product_validations(ws, end_row)
    add_product_conditional_formatting(ws, end_row)
    for row_idx, data in enumerate(EJEMPLO_ROWS, start=2):
        for col, value in data.items():
            ws[f"{col}{row_idx}"] = value
    ws.merge_cells(start_row=6, start_column=1, end_row=6, end_column=len(COLUMNS))
    note = ws.cell(
        row=6,
        column=1,
        value="Ejemplo de referencia. No copie estas filas a la hoja Productos: registre sus productos reales en la hoja Productos.",
    )
    note.font = Font(name="Calibri", size=10, bold=True, color=AMBER_TEXT)
    note.fill = PatternFill("solid", fgColor=AMBER_FILL)
    note.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[6].height = 24
    return ws


def build_categorias(wb):
    ws = wb.create_sheet("Categorías")
    ws.sheet_properties.tabColor = "C77700"
    ws.sheet_view.showGridLines = False
    headers = [
        ("Categoría", 28),
        ("Origen", 14),
        ("Descripción / uso", 48),
        ("Estado de revisión", 20),
        ("Categoría final estandarizada", 28),
        ("Notas de revisión", 42),
    ]
    style_header(ws, [h[0] for h in headers], [h[1] for h in headers])
    ws.row_dimensions[1].height = 32
    for idx, (cat, desc) in enumerate(EXISTING_CATEGORIES, start=2):
        ws.cell(row=idx, column=1, value=cat)
        ws.cell(row=idx, column=2, value="Existente")
        ws.cell(row=idx, column=3, value=desc)
        ws.cell(row=idx, column=4, value="Aprobada")
        ws.cell(row=idx, column=5, value=cat)
        ws.cell(row=idx, column=6, value="Categoría existente del sistema.")
    # Filas para propuestas (hasta la fila 60)
    for row in range(6, 61):
        ws.cell(row=row, column=2, value="Propuesta")
        ws.cell(row=row, column=4, value="Pendiente")

    for row in range(2, 61):
        for col in range(1, 7):
            cell = ws.cell(row=row, column=col)
            cell.font = FONT_BODY
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=(col in (3, 6)))
            if row >= 6:
                cell.fill = FORMULA_FILL if col == 5 else INPUT_FILL
            else:
                cell.fill = WHITE_FILL
    # Validaciones
    dv_origen = DataValidation(type="list", formula1="Listas!$E$2:$E$3", allow_blank=True,
                               showErrorMessage=True, errorTitle="Valor no válido", error="Seleccione Existente o Propuesta.")
    ws.add_data_validation(dv_origen)
    dv_origen.add("B2:B60")
    dv_estado = DataValidation(type="list", formula1="Listas!$F$2:$F$5", allow_blank=True,
                               showErrorMessage=True, errorTitle="Valor no válido", error="Seleccione un estado de revisión.")
    ws.add_data_validation(dv_estado)
    dv_estado.add("D2:D60")
    # Formato condicional de estado
    ws.conditional_formatting.add(
        "D2:D60",
        FormulaRule(formula=['$D2="Aprobada"'], fill=PatternFill("solid", fgColor=GREEN_FILL), font=Font(color=GREEN_TEXT, bold=True)),
    )
    ws.conditional_formatting.add(
        "D2:D60",
        FormulaRule(formula=['$D2="Pendiente"'], fill=PatternFill("solid", fgColor=AMBER_FILL), font=Font(color=AMBER_TEXT)),
    )
    ws.conditional_formatting.add(
        "D2:D60",
        FormulaRule(formula=['$D2="Rechazada"'], fill=PatternFill("solid", fgColor=RED_FILL), font=Font(color=RED_TEXT)),
    )
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:F60"
    ws.cell(row=1, column=1).comment = Comment(
        "Agregue aquí las categorías nuevas (una por fila) antes de usarlas en la hoja Productos. "
        "La revisión y estandarización se registra en las columnas D, E y F.",
        "TorniAlum",
        width=330,
        height=130,
    )
    return ws


def build_presentaciones(wb):
    ws = wb.create_sheet("Presentaciones")
    ws.sheet_properties.tabColor = "7F8C8D"
    ws.sheet_view.showGridLines = False
    headers = [
        ("Presentación estándar", 24),
        ("Unidades que incluye", 18),
        ("Columnas en hoja Productos", 28),
        ("Regla", 62),
    ]
    style_header(ws, [h[0] for h in headers], [h[1] for h in headers])
    rows = [
        ("Unidad", 1, "E (Unidad base), M y N (precios)", "Presentación base obligatoria. Todo el inventario se controla en Unidad."),
        ("Media docena", 6, "O (¿Aplica?), P y Q (precios)", "Activar solo si el producto se vende por media docena. Precio por las 6 unidades."),
        ("Docena", 12, "R (¿Aplica?), S y T (precios)", "Activar solo si el producto se vende por docena. Precio por las 12 unidades."),
        ("Medio ciento", 50, "U (¿Aplica?), V y W (precios)", "Activar solo si el producto se vende por medio ciento. Precio por las 50 unidades."),
        ("Ciento", 100, "X (¿Aplica?), Y y Z (precios)", "Activar solo si el producto se vende por ciento. Precio por las 100 unidades."),
    ]
    for r_idx, row in enumerate(rows, start=2):
        for c_idx, value in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)
            cell.font = FONT_BODY if c_idx != 1 else FONT_BODY_BOLD
            cell.border = BORDER
            cell.fill = WHITE_FILL
            cell.alignment = Alignment(vertical="center", wrap_text=(c_idx == 4), horizontal="center" if c_idx == 2 else "left")
        ws.row_dimensions[r_idx].height = 30
    ws.merge_cells("A8:D8")
    note = ws.cell(
        row=8,
        column=1,
        value="Los factores de conversión son fijos y no se editan en la plantilla. El sistema los configura automáticamente en cada producto.",
    )
    note.font = Font(name="Calibri", size=10, italic=True, color="555555")
    note.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[8].height = 30
    return ws


def build_resumen(wb):
    ws = wb.create_sheet("Resumen")
    ws.sheet_properties.tabColor = BRAND_DARK
    ws.sheet_view.showGridLines = False
    widths = {"A": 3, "B": 44, "C": 20, "D": 4, "E": 30, "F": 16}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    ws.merge_cells("B2:C2")
    title = ws.cell(row=2, column=2, value="Resumen automático del catálogo e inventario")
    title.font = FONT_TITLE
    title.alignment = Alignment(vertical="center")
    ws.row_dimensions[2].height = 30
    ws.merge_cells("B3:F3")
    sub = ws.cell(row=3, column=2, value="Los valores se calculan solos desde la hoja Productos. No escribir en esta hoja.")
    sub.font = FONT_SUBTITLE
    sub.alignment = Alignment(vertical="center")

    def section(row, text):
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=3)
        cell = ws.cell(row=row, column=2, value=text)
        cell.fill = HEADER_FILL
        cell.font = FONT_HEADER
        cell.alignment = Alignment(vertical="center", horizontal="left")
        ws.row_dimensions[row].height = 22

    def metric(row, label, formula, fmt):
        lc = ws.cell(row=row, column=2, value=label)
        lc.font = FONT_BODY
        lc.border = BORDER
        lc.fill = WHITE_FILL
        vc = ws.cell(row=row, column=3, value=formula)
        vc.font = FONT_BODY_BOLD
        vc.number_format = fmt
        vc.border = BORDER
        vc.fill = FORMULA_FILL
        vc.alignment = Alignment(horizontal="right", vertical="center")
        ws.row_dimensions[row].height = 20

    section(5, "Catálogo")
    metric(
        6,
        "Productos registrados",
        '=SUMPRODUCT(--(((Productos!A2:A501<>"")+(Productos!B2:B501<>""))>0))',
        "#,##0",
    )
    metric(7, "Productos activos", '=C6-COUNTIF(Productos!G2:G501,"No")', "#,##0")
    metric(
        8,
        "Categorías utilizadas",
        '=SUMPRODUCT((Productos!C2:C501<>"")/COUNTIF(Productos!C2:C501,Productos!C2:C501&""))',
        "#,##0",
    )
    metric(9, "Productos con validación OK", '=COUNTIF(Productos!AF2:AF501,"OK")', "#,##0")
    metric(10, "Productos con validación REVISAR", '=COUNTIF(Productos!AF2:AF501,"REVISAR")', "#,##0")

    section(12, "Inventario inicial (unidades base)")
    metric(13, "Unidades Tienda", "=SUM(Productos!H2:H501)", QTY_FMT)
    metric(14, "Unidades Tienda norte", "=SUM(Productos!I2:I501)", QTY_FMT)
    metric(15, "Unidades totales", "=SUM(Productos!J2:J501)", QTY_FMT)

    section(17, "Valores en Quetzales (Q)")
    metric(18, "Valor del inventario inicial al costo", "=SUM(Productos!AA2:AA501)", CURRENCY_FMT)
    metric(19, "Ingreso potencial Minorista (venta por Unidad)", "=SUM(Productos!AB2:AB501)", CURRENCY_FMT)
    metric(20, "Ingreso potencial Mayorista (venta por Unidad)", "=SUM(Productos!AC2:AC501)", CURRENCY_FMT)
    metric(21, "Margen bruto potencial Minorista (Q)", "=IFERROR(C19-C18,0)", CURRENCY_FMT)
    metric(22, "Margen bruto potencial Minorista (%)", "=IFERROR((C19-C18)/C19,0)", PERCENT_FMT)

    # Tabla de productos por categoría
    section(24, "Productos por categoría")
    ws["B25"] = "Categoría"
    ws["C25"] = "Productos"
    for c in ("B25", "C25"):
        ws[c].fill = PatternFill("solid", fgColor="DCE6F5")
        ws[c].font = FONT_BODY_BOLD
        ws[c].border = BORDER
        ws[c].alignment = Alignment(vertical="center", horizontal="left" if c == "B25" else "right")

    start_cat_row = 26
    for i in range(40):
        cat_src_row = i + 2
        r = start_cat_row + i
        cat_cell = ws.cell(row=r, column=2, value=f"=IF('Categorías'!A{cat_src_row}=\"\",\"\",'Categorías'!A{cat_src_row})")
        cnt_cell = ws.cell(row=r, column=3, value=f'=IF(B{r}="","",COUNTIF(Productos!$C$2:$C$501,B{r}))')
        for cell in (cat_cell, cnt_cell):
            cell.font = FONT_BODY
            cell.border = BORDER
            cell.fill = WHITE_FILL
        cat_cell.alignment = Alignment(vertical="center")
        cnt_cell.alignment = Alignment(horizontal="right", vertical="center")
        cnt_cell.number_format = "#,##0"

    note_row = start_cat_row + 40 + 1
    ws.merge_cells(start_row=note_row, start_column=2, end_row=note_row, end_column=3)
    note = ws.cell(
        row=note_row,
        column=2,
        value="Nota: los ingresos potenciales son referenciales y asumen que todo el stock inicial se vende por Unidad, a precio de lista y sin IVA.",
    )
    note.font = Font(name="Calibri", size=9, italic=True, color="555555")
    note.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[note_row].height = 30
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_listas(wb):
    ws = wb.create_sheet("Listas")
    ws.sheet_properties.tabColor = "7F8C8D"
    ws.sheet_view.showGridLines = False
    groups = [
        ("A", "Presentaciones estándar", ["Unidad", "Media docena", "Docena", "Medio ciento", "Ciento"]),
        ("B", "Unidades que incluye", [1, 6, 12, 50, 100]),
        ("C", "Sí / No", ["Sí", "No"]),
        ("D", "Unidad base", ["Unidad"]),
        ("E", "Origen de categoría", ["Existente", "Propuesta"]),
        ("F", "Estado de revisión", ["Pendiente", "Aprobada", "Rechazada", "Requiere aclaración"]),
        ("G", "Almacenes", ["Tienda", "Tienda norte"]),
    ]
    for col, title, values in groups:
        cell = ws[f"{col}1"]
        cell.value = title
        cell.fill = HEADER_FILL
        cell.font = FONT_HEADER
        cell.border = HEADER_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[col].width = 24 if col in ("A", "F") else 18
        for row_idx, value in enumerate(values, start=2):
            c = ws[f"{col}{row_idx}"]
            c.value = value
            c.font = FONT_BODY
            c.border = BORDER
            c.fill = WHITE_FILL
            c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 34
    ws.merge_cells("A8:G8")
    note = ws.cell(
        row=8,
        column=1,
        value="Catálogos internos para las listas desplegables. No modificar esta hoja.",
    )
    note.font = Font(name="Calibri", size=10, italic=True, color="555555")
    return ws


def main():
    wb = Workbook()
    build_instrucciones(wb)
    build_productos(wb)
    build_categorias(wb)
    build_presentaciones(wb)
    build_resumen(wb)
    build_ejemplo(wb)
    build_listas(wb)

    # Rango dinámico de categorías: incluye solo celdas no vacías desde A2.
    wb.defined_names.add(
        DefinedName(
            "CategoriasLista",
            attr_text=f"OFFSET('Categorías'!$A$2,0,0,MAX(1,COUNTA('Categorías'!$A$2:$A${MAX_CAT_ROW})),1)",
        )
    )

    wb.properties.title = "Plantilla de Productos, Precios e Inventario Inicial - TorniAlum"
    wb.properties.subject = "Levantamiento de catálogo e inventario"
    wb.properties.creator = "TorniAlum"
    wb.properties.company = "TorniAlum"
    wb.properties.language = "es"
    wb.calculation.fullCalcOnLoad = True
    wb.calculation.forceFullCalc = True
    wb.active = 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"Plantilla generada: {OUT}")


if __name__ == "__main__":
    main()
