-- labcoat skeleton support for Markdown, R Markdown and Quarto: [text still to write]{.lcskel} renders as a highlighted
-- "To write" box in PDF and Word output; HTML uses lcskel.css. Quarto: `filters: [lcskel.lua]` and
-- `css: lcskel.css` in the YAML. R Markdown: `pandoc_args: ["--lua-filter=lcskel.lua"]`.
-- Gate 6 fails while any {.lcskel} span or <!-- lc: --> guidance comment is left; <!-- lc:values --> may stay.
function Span(el)
  if not el.classes:includes("lcskel") then return nil end
  if FORMAT:match("latex") then
    local out = { pandoc.RawInline("latex", "\\colorbox{yellow!25}{\\textbf{To write:} ") }
    for _, x in ipairs(el.content) do table.insert(out, x) end
    table.insert(out, pandoc.RawInline("latex", "}"))
    return out
  elseif FORMAT:match("html") then
    return nil
  end
  local out = { pandoc.Strong({ pandoc.Str("[To write:") }), pandoc.Space() }
  for _, x in ipairs(el.content) do table.insert(out, x) end
  table.insert(out, pandoc.Str("]"))
  return out
end
