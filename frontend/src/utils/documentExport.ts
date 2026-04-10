type PdfFont = "regular" | "bold" | "italic" | "mono";

type PdfLine = {
  text: string;
  font: PdfFont;
  fontSize: number;
  x: number;
  color: [number, number, number];
  lineHeight: number;
  gapAfter: number;
  dividerAfter?: boolean;
};

const PDF = {
  pageWidth: 612,
  pageHeight: 792,
  topBandHeight: 96,
  marginX: 56,
  bodyTop: 560,
  bodyBottom: 64,
  titleColor: [238, 0, 0] as [number, number, number],
  textColor: [28, 28, 32] as [number, number, number],
  mutedColor: [104, 104, 112] as [number, number, number],
  softColor: [214, 214, 220] as [number, number, number],
};

function escapePdfText(value: string) {
  return value
    .replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(")
    .replace(/\)/g, "\\)");
}

function wrapText(text: string, maxChars: number) {
  const words = text.split(/\s+/).filter(Boolean);
  if (words.length === 0) {
    return [""];
  }

  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    const next = current ? `${current} ${word}` : word;
    if (next.length > maxChars && current) {
      lines.push(current);
      current = word;
      continue;
    }
    current = next;
  }
  if (current) {
    lines.push(current);
  }
  return lines;
}

function plainText(markdownText: string) {
  return markdownText
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/__(.*?)__/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\[(.*?)\]\((.*?)\)/g, "$1")
    .trim();
}

function normalizeMarkdown(markdown: string) {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const normalized: string[] = [];
  let inCodeBlock = false;

  for (const rawLine of lines) {
    const line = rawLine.replace(/\s+$/g, "");
    const trimmed = line.trim();

    if (trimmed.startsWith("```")) {
      if (normalized.length > 0 && normalized[normalized.length - 1] !== "") {
        normalized.push("");
      }
      normalized.push(trimmed);
      inCodeBlock = !inCodeBlock;
      continue;
    }

    if (inCodeBlock) {
      normalized.push(line);
      continue;
    }

    if (!trimmed) {
      if (normalized.length > 0 && normalized[normalized.length - 1] !== "") {
        normalized.push("");
      }
      continue;
    }

    if (/^#{1,6}\s+/.test(trimmed)) {
      if (normalized.length > 0 && normalized[normalized.length - 1] !== "") {
        normalized.push("");
      }
      normalized.push(trimmed);
      normalized.push("");
      continue;
    }

    normalized.push(line);
  }

  const finalLines = normalized.join("\n").replace(/\n{3,}/g, "\n\n").trim();
  return `${finalLines}\n`;
}

function extractTitle(markdown: string) {
  const normalized = normalizeMarkdown(markdown);
  const titleMatch = normalized.match(/^#\s+(.+)$/m);
  return plainText(titleMatch?.[1] || "Aline AI Core Documentation");
}

function extractSubtitle(markdown: string) {
  const normalized = normalizeMarkdown(markdown);
  const lines = normalized.split("\n");
  for (let index = 0; index < lines.length; index += 1) {
    const trimmed = lines[index].trim();
    if (!trimmed || trimmed.startsWith("#")) {
      continue;
    }
    return plainText(trimmed.replace(/^>\s*/, ""));
  }
  return "Clear, business-friendly project documentation generated from the current repository.";
}

function markdownToPdfLines(markdown: string): PdfLine[] {
  const result: PdfLine[] = [];
  const normalized = normalizeMarkdown(markdown);
  const lines = normalized.split("\n");
  let inCodeBlock = false;
  let firstH1Consumed = false;

  for (const rawLine of lines) {
    const line = rawLine.trimEnd();
    const trimmed = line.trim();
    const cleanedLine = plainText(trimmed);

    if (!trimmed) {
      result.push({
        text: "",
        font: "regular",
        fontSize: 11.5,
        x: PDF.marginX,
        color: PDF.textColor,
        lineHeight: 14,
        gapAfter: 8,
      });
      continue;
    }

    if (trimmed.startsWith("```")) {
      inCodeBlock = !inCodeBlock;
      result.push({
        text: inCodeBlock ? "Code example" : "",
        font: "bold",
        fontSize: 10,
        x: PDF.marginX,
        color: PDF.mutedColor,
        lineHeight: 12,
        gapAfter: inCodeBlock ? 8 : 12,
      });
      continue;
    }

    if (inCodeBlock) {
      wrapText(plainText(line), 68).forEach((item, index, items) => {
        result.push({
          text: item,
          font: "mono",
          fontSize: 9.5,
          x: PDF.marginX + 14,
          color: PDF.textColor,
          lineHeight: 12,
          gapAfter: index === items.length - 1 ? 10 : 0,
        });
      });
      continue;
    }

    const heading = trimmed.match(/^(#{1,3})\s+(.*)$/);
    if (heading) {
      const level = heading[1].length;
      if (level === 1 && !firstH1Consumed) {
        firstH1Consumed = true;
        continue;
      }
      const fontSize = level === 1 ? 22 : level === 2 ? 16 : 13;
      const x = level === 3 ? PDF.marginX + 4 : PDF.marginX;
      const color = level === 2 ? PDF.titleColor : PDF.textColor;
      wrapText(plainText(heading[2].trim()), level === 1 ? 40 : 52).forEach((item, index, items) => {
        result.push({
          text: item,
          font: "bold",
          fontSize,
          x,
          color,
          lineHeight: fontSize + 2,
          gapAfter: index === items.length - 1 ? (level === 2 ? 10 : 8) : 0,
          dividerAfter: level === 2 && index === items.length - 1,
        });
      });
      continue;
    }

    const quote = trimmed.match(/^>\s?(.*)$/);
    if (quote) {
      wrapText(plainText(quote[1].trim()), 74).forEach((item, index, items) => {
        result.push({
          text: item,
          font: "italic",
          fontSize: 11,
          x: PDF.marginX + 18,
          color: PDF.mutedColor,
          lineHeight: 14,
          gapAfter: index === items.length - 1 ? 10 : 0,
        });
      });
      continue;
    }

    const bullet = trimmed.match(/^[-*]\s+(.*)$/);
    if (bullet) {
      wrapText(`• ${plainText(bullet[1].trim())}`, 76).forEach((item, index, items) => {
        result.push({
          text: item,
          font: "regular",
          fontSize: 11.5,
          x: PDF.marginX + 10,
          color: PDF.textColor,
          lineHeight: 15,
          gapAfter: index === items.length - 1 ? 6 : 0,
        });
      });
      continue;
    }

    const numbered = trimmed.match(/^(\d+)\.\s+(.*)$/);
    if (numbered) {
      wrapText(`${numbered[1]}. ${plainText(numbered[2].trim())}`, 76).forEach((item, index, items) => {
        result.push({
          text: item,
          font: "regular",
          fontSize: 11.5,
          x: PDF.marginX + 10,
          color: PDF.textColor,
          lineHeight: 15,
          gapAfter: index === items.length - 1 ? 6 : 0,
        });
      });
      continue;
    }

    wrapText(cleanedLine, 82).forEach((item, index, items) => {
      result.push({
        text: item,
        font: "regular",
        fontSize: 11.5,
        x: PDF.marginX,
        color: PDF.textColor,
        lineHeight: 15,
        gapAfter: index === items.length - 1 ? 8 : 0,
      });
    });
  }

  return result;
}

function rgb(color: [number, number, number]) {
  const [r, g, b] = color.map((value) => Number((value / 255).toFixed(3)));
  return `${r} ${g} ${b}`;
}

function fontResource(font: PdfFont) {
  switch (font) {
    case "bold":
      return "F2";
    case "italic":
      return "F3";
    case "mono":
      return "F4";
    default:
      return "F1";
  }
}

function drawText(
  stream: string,
  {
    font,
    fontSize,
    x,
    y,
    text,
    color,
  }: {
    font: PdfFont;
    fontSize: number;
    x: number;
    y: number;
    text: string;
    color: [number, number, number];
  },
) {
  return `${stream}BT\n/${fontResource(font)} ${fontSize} Tf\n${rgb(color)} rg\n1 0 0 1 ${x} ${y} Tm\n(${escapePdfText(text)}) Tj\nET\n`;
}

function drawRect(
  stream: string,
  {
    x,
    y,
    width,
    height,
    color,
  }: {
    x: number;
    y: number;
    width: number;
    height: number;
    color: [number, number, number];
  },
) {
  return `${stream}${rgb(color)} rg\n${x} ${y} ${width} ${height} re\nf\n`;
}

function drawLine(
  stream: string,
  {
    x1,
    y1,
    x2,
    y2,
    color,
    width,
  }: {
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    color: [number, number, number];
    width: number;
  },
) {
  return `${stream}${rgb(color)} RG\n${width} w\n${x1} ${y1} m\n${x2} ${y2} l\nS\n`;
}

function buildPdf(markdown: string): Uint8Array {
  const normalized = normalizeMarkdown(markdown);
  const title = extractTitle(normalized);
  const subtitle = extractSubtitle(normalized);
  const pdfLines = markdownToPdfLines(normalized);
  const titleLines = wrapText(title, 28);
  const subtitleLines = wrapText(subtitle, 58);
  const pageStreams: string[] = [];
  const generatedLabel = `Generated by Aline AI Core on ${new Date().toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  })}`;

  let currentStream = "";
  let currentPage = 1;
  let currentY = PDF.bodyTop;

  const beginPage = () => {
    currentStream = "";
    currentStream = drawRect(currentStream, {
      x: 0,
      y: PDF.pageHeight - PDF.topBandHeight,
      width: PDF.pageWidth,
      height: PDF.topBandHeight,
      color: PDF.titleColor,
    });
    if (currentPage === 1) {
      currentStream = drawRect(currentStream, {
        x: PDF.marginX,
        y: 618,
        width: PDF.pageWidth - (PDF.marginX * 2),
        height: 104,
        color: [250, 245, 245],
      });
      let titleY = 674;
      titleLines.forEach((line, index) => {
        currentStream = drawText(currentStream, {
          font: "bold",
          fontSize: index === 0 ? 24 : 20,
          x: PDF.marginX + 16,
          y: titleY,
          text: line,
          color: PDF.textColor,
        });
        titleY -= index === 0 ? 28 : 24;
      });
      let subtitleY = titleY - 6;
      subtitleLines.slice(0, 3).forEach((line) => {
        currentStream = drawText(currentStream, {
          font: "regular",
          fontSize: 11.5,
          x: PDF.marginX + 16,
          y: subtitleY,
          text: line,
          color: PDF.mutedColor,
        });
        subtitleY -= 16;
      });
      currentStream = drawText(currentStream, {
        font: "italic",
        fontSize: 10,
        x: PDF.marginX,
        y: 598,
        text: generatedLabel,
        color: PDF.mutedColor,
      });
      currentStream = drawLine(currentStream, {
        x1: PDF.marginX,
        y1: 584,
        x2: PDF.pageWidth - PDF.marginX,
        y2: 584,
        color: PDF.softColor,
        width: 1,
      });
      currentY = 548;
    } else {
      currentStream = drawText(currentStream, {
        font: "bold",
        fontSize: 18,
        x: PDF.marginX,
        y: 704,
        text: `${title} (continued)`,
        color: [255, 255, 255],
      });
      currentY = 666;
      currentStream = drawLine(currentStream, {
        x1: PDF.marginX,
        y1: 688,
        x2: PDF.pageWidth - PDF.marginX,
        y2: 688,
        color: [255, 255, 255],
        width: 0.8,
      });
    }
  };

  const endPage = () => {
    currentStream = drawLine(currentStream, {
      x1: PDF.marginX,
      y1: 42,
      x2: PDF.pageWidth - PDF.marginX,
      y2: 42,
      color: PDF.softColor,
      width: 1,
    });
    currentStream = drawText(currentStream, {
      font: "regular",
      fontSize: 9,
      x: PDF.marginX,
      y: 26,
      text: "Aline AI Core documentation export",
      color: PDF.mutedColor,
    });
    currentStream = drawText(currentStream, {
      font: "regular",
      fontSize: 9,
      x: PDF.pageWidth - PDF.marginX - 16,
      y: 26,
      text: String(currentPage),
      color: PDF.mutedColor,
    });
    pageStreams.push(currentStream);
    currentPage += 1;
  };

  beginPage();

  for (const line of pdfLines) {
    const needed = line.text ? line.lineHeight + line.gapAfter + (line.dividerAfter ? 10 : 0) : line.gapAfter;
    if (currentY - needed < PDF.bodyBottom) {
      endPage();
      beginPage();
    }

    if (line.text) {
      currentStream = drawText(currentStream, {
        font: line.font,
        fontSize: line.fontSize,
        x: line.x,
        y: currentY,
        text: line.text,
        color: line.color,
      });
      currentY -= line.lineHeight;
    }

    if (line.dividerAfter) {
      currentStream = drawLine(currentStream, {
        x1: PDF.marginX,
        y1: currentY - 2,
        x2: PDF.pageWidth - PDF.marginX,
        y2: currentY - 2,
        color: PDF.softColor,
        width: 1,
      });
      currentY -= 8;
    }

    currentY -= line.gapAfter;
  }

  endPage();

  const objects: string[] = [];
  let nextId = 1;
  const reserveId = () => nextId++;

  const catalogId = reserveId();
  const pagesId = reserveId();
  const fontRegularId = reserveId();
  const fontBoldId = reserveId();
  const fontItalicId = reserveId();
  const fontMonoId = reserveId();

  const contentIds = pageStreams.map(() => reserveId());
  const pageObjectIds = pageStreams.map(() => reserveId());

  objects[catalogId] = `${catalogId} 0 obj\n<< /Type /Catalog /Pages ${pagesId} 0 R >>\nendobj\n`;
  objects[pagesId] = `${pagesId} 0 obj\n<< /Type /Pages /Count ${pageStreams.length} /Kids [${pageObjectIds.map((id) => `${id} 0 R`).join(" ")}] >>\nendobj\n`;
  objects[fontRegularId] = `${fontRegularId} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n`;
  objects[fontBoldId] = `${fontBoldId} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n`;
  objects[fontItalicId] = `${fontItalicId} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique >>\nendobj\n`;
  objects[fontMonoId] = `${fontMonoId} 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n`;

  pageStreams.forEach((stream, index) => {
    const contentId = contentIds[index];
    const pageId = pageObjectIds[index];
    const length = new TextEncoder().encode(stream).length;
    objects[contentId] = `${contentId} 0 obj\n<< /Length ${length} >>\nstream\n${stream}endstream\nendobj\n`;
    objects[pageId] = `${pageId} 0 obj\n<< /Type /Page /Parent ${pagesId} 0 R /MediaBox [0 0 ${PDF.pageWidth} ${PDF.pageHeight}] /Resources << /Font << /F1 ${fontRegularId} 0 R /F2 ${fontBoldId} 0 R /F3 ${fontItalicId} 0 R /F4 ${fontMonoId} 0 R >> >> /Contents ${contentId} 0 R >>\nendobj\n`;
  });

  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [0];
  for (let id = 1; id < nextId; id += 1) {
    offsets[id] = new TextEncoder().encode(pdf).length;
    pdf += objects[id];
  }

  const xrefOffset = new TextEncoder().encode(pdf).length;
  pdf += `xref\n0 ${nextId}\n`;
  pdf += "0000000000 65535 f \n";
  for (let id = 1; id < nextId; id += 1) {
    pdf += `${String(offsets[id]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${nextId} /Root ${catalogId} 0 R >>\nstartxref\n${xrefOffset}\n%%EOF`;

  return new TextEncoder().encode(pdf);
}

function triggerDownload(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function downloadMarkdown(markdown: string, fileName: string) {
  const normalized = normalizeMarkdown(markdown);
  triggerDownload(
    new Blob([normalized], { type: "text/markdown;charset=utf-8" }),
    fileName,
  );
}

export function downloadPdf(markdown: string, fileName: string) {
  const bytes = buildPdf(markdown);
  triggerDownload(new Blob([bytes], { type: "application/pdf" }), fileName);
}
