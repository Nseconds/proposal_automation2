# 10 DOCX XML Engine

## 1. Microsoft OpenXML Package Structure

A Microsoft Word `.docx` file is a zipped OPC (Open Packaging Conventions) archive. Key XML streams inside the package include:

```
document.docx (ZIP archive)
 ├── [Content_Types].xml
 ├── _rels/
 └── word/
      ├── document.xml       # Main body, cover text boxes, tables, sections
      ├── header1.xml        # Default header banner artwork & reference numbers
      ├── footer1.xml        # Footer graphics, page numbers & reference numbers
      ├── styles.xml         # Paragraph & character styles
      ├── settings.xml       # Document settings
      └── media/             # Embedded PNG, JPEG, SVG vector artwork
```

---

## 2. Core OpenXML Elements Explained

```xml
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>                  <!-- Paragraph -->
      <w:pPr>               <!-- Paragraph Properties -->
        <w:pageBreakBefore/> <!-- Page break before trigger -->
        <w:spacing w:before="240"/> <!-- Top spacing in twips -->
      </w:pPr>
      <w:r>                 <!-- Run (Text container with shared formatting) -->
        <w:rPr>             <!-- Run Properties (Font, size, color, bold) -->
          <w:b/>
          <w:color w:val="FFFFFF"/>
        </w:rPr>
        <w:t>Sample Text</w:t> <!-- Actual Text Node -->
      </w:r>
    </w:p>
    <w:tbl>                 <!-- Table -->
      <w:tr>                <!-- Table Row -->
        <w:tc>              <!-- Table Cell -->
          <w:p><w:r><w:t>Cell Value</w:t></w:r></w:p>
        </w:tc>
      </w:tr>
    </w:tbl>
  </w:body>
</w:document>
```

---

## 3. Rationale: Why Modify XML Directly?

1. **Artwork Preservation**: High-level libraries (like basic `python-docx` default setters) wipe out complex DrawingML vector artwork, VML shapes, text box insets, and Choice/Fallback markup.
2. **Minimal Touch Principle**: The system unzips the master template package, locates target `<w:t>` text nodes via `lxml.etree` XPath, and updates only the text content while preserving run properties (`rPr`), fonts, margins, and drawing relationships.
3. **No Global Overwrites**: High-level commands like `paragraph.text = "..."` destroy child XML elements (bolding, font tags, line breaks, shapes). Direct XML manipulation prevents document corruption.
