"""Generate data/sample/renewable_energy_report.pdf — a small narrative
report used to demo the PDF pipeline (dev-only, needs fpdf2)."""

import sys
from pathlib import Path

from fpdf import FPDF

OUT = Path(__file__).resolve().parents[1] / "data" / "sample" / "renewable_energy_report.pdf"

PAGES = [
    ("Global Renewable Energy Outlook",
     """This report reviews the state of renewable electricity generation across major
economies, with a focus on solar and wind. The last decade has been defined by a
steep decline in technology costs: utility-scale solar module prices fell by more
than 80 percent, and onshore wind turbine costs dropped by roughly 40 percent.

Cost decline, not climate policy alone, explains most of the acceleration in
deployment. In several markets, new solar capacity is now cheaper than operating
existing fossil plants. Analysts describe this as the tipping point where
renewables shifted from subsidy-driven to economics-driven growth.

Grid integration remains the central engineering challenge. Solar and wind are
variable sources, so their growing share increases the need for storage, demand
response, and cross-border interconnection."""),
    ("Regional Dynamics",
     """China dominates absolute deployment, adding more solar capacity each year than
the rest of the world combined in recent years. Its wind fleet has also grown at
double-digit rates, driven by both onshore build-out and a rapidly expanding
offshore segment.

Europe shows a different pattern: Germany leads in installed capacity per capita,
while Spain benefits from exceptional solar irradiance and has become one of the
cheapest places in the world to produce solar power. France remains distinctive
because its low-carbon electricity mix is anchored by nuclear rather than
renewables, with hydro as its largest renewable source.

Morocco stands out in Africa: the Noor complex near Ouarzazate is among the
largest concentrated solar power installations in the world, and the country
aims to cover more than half of its electricity capacity from renewables. Wind
farms along the Atlantic coast benefit from some of the best capacity factors
in the region."""),
    ("Outlook and Risks",
     """Storage economics are the key uncertainty for the next decade. Lithium-ion
battery pack prices have fallen sharply, but grid-scale storage durations beyond
four hours remain expensive, which limits how far solar can displace evening
peak generation.

Supply chains are a second risk. Polysilicon, rare-earth magnets for turbines,
and grid transformers all showed acute bottlenecks in recent years. Countries
are responding with industrial policy aimed at diversifying manufacturing.

Permitting and grid connection queues, rather than capital, are now the main
bottleneck in mature markets. Reform of permitting processes is widely seen as
the cheapest single lever to accelerate deployment."""),
]


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=18)
    for title, body in PAGES:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 12, title, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 11)
        for para in body.strip().split("\n\n"):
            pdf.multi_cell(0, 6, para.replace("\n", " "))
            pdf.ln(3)
    pdf.output(str(OUT))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(main())
