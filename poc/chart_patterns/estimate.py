"""Hours behind docs/chartismo: judgement inputs, arithmetic kept reproducible.

Unit: hours of a senior developer, own tests included, independent audit apart.
Scenarios shift every input the same way: conservative = building is 20% cheaper
and reusing 20% dearer; optimistic = the reverse. If reuse does not pay it is
dropped, losing only the audit hours.
"""
# name: scratch, audit, adapt, integrate, tests, maintenance of the first year
CORE = {
    "Velas (TA-Lib)": (32, 2, 1, 4, 3, 2),
    "Líneas y ajuste (neurotrader888)": (14, 1, 2, 2, 4, 1),
    "Hombro-cabeza-hombro (neurotrader888)": (22, 1, 5, 3, 5, 1),
    "Banderas y banderines (neurotrader888)": (20, 1, 8, 3, 6, 1),
    "Dobles techos y suelos (referencia CPRL)": (14, 1, 5, 2, 4, 0),
    "Triángulos, cuñas y rectángulos (referencia CPRL)": (34, 3, 14, 4, 8, 1),
}
OPTIONAL = {
    "Taza, taza con asa y base (referencia CPRL)": (24, 2, 10, 2, 6, 1),
    "Armónicos (neurotrader888, Harmonic-Trading-Lab)": (26, 2, 7, 3, 6, 1),
    "Huecos FVG y bloques (smart-money-concepts)": (14, 1, 4, 2, 4, 1),
}
OWN = {"Contrato de figura y estados": 10, "Llevar el banco de pruebas a tests/": 6,
       "Filtro, calibración y validación con datos reales": 45, "Motor, evidencias y API": 20,
       "Capa del visor": 10, "Documentación y revisión independiente": 16}


def saving(row, k):
    scratch, audit, *rest = row
    return max(scratch*(1+k)-(audit+sum(rest))*(1-k), -audit*(1-k))


for title, table in (("CORE", CORE), ("OPTIONAL", OPTIONAL)):
    print(title)
    for name, row in table.items():
        print(f"| {name} | "+" | ".join(map(str, row))+f" | {sum(row[1:])} | "
              + " | ".join(f"{saving(row, k):.0f}" for k in (-.2, 0, .2))+" |")
    print("total", [sum(r[i] for r in table.values()) for i in range(6)],
          [round(sum(saving(r, k) for r in table.values())) for k in (-.2, 0, .2)])
own = sum(OWN.values())
for k in (-.2, 0, .2):
    build = sum(r[0] for r in CORE.values())*(1+k)
    s = sum(saving(r, k) for r in CORE.values())
    rest = own*(1+k)
    print(f"k={k}: all in-house {build+rest:.0f}, own part {rest:.0f}, saving {s:.0f}, "
          f"total {build+rest-s:.0f}, share {100*s/(build+rest):.0f}%, of detectors {100*s/build:.0f}%")

# Cost range of the recommended option: everything moves together, and the
# filter (25 h in stage 1, 20 h in stage 2) may take twice as long.
STAGES = {"etapa 1": (126, 25), "etapa 2": (79, 20)}
for name, (hours, filtering) in STAGES.items():
    print(name, [round(hours*k) for k in (.8, 1, 1.2)], round((hours+filtering)*1.2))
print("sin abandonar", [round(sum(r[0]*(1+k)-sum(r[1:])*(1-k) for r in CORE.values())) for k in (-.2, 0, .2)])
