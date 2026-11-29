from dataclasses import dataclass


@dataclass(frozen=True)
class CompanySpec:
    name: str
    dataset_directory: str


COMPANIES: tuple[CompanySpec, ...] = (
    CompanySpec(name="ZX Bank", dataset_directory="ZX Bank"),
    CompanySpec(name="Aventro Motors", dataset_directory="Aventro Motors"),
    CompanySpec(name="Cendara University", dataset_directory="Cendara University"),
    CompanySpec(name="CloudWay", dataset_directory="CloudWay-24"),
    CompanySpec(name="Velvera Technologies", dataset_directory="Velvera Technologies"),
)


def get_company(company: str) -> CompanySpec:
    for spec in COMPANIES:
        if spec.name == company:
            return spec
    supported = ", ".join(spec.name for spec in COMPANIES)
    raise ValueError(f"Unknown company '{company}'. Supported companies: {supported}")
