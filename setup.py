from setuptools import find_packages, setup

setup(
    name="kalkulisto_br",
    version="0.1.0",
    description="Brazilian fiscal localization and specialist workflows for Frappe/ERPNext",
    author="Kalkulisto",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    package_data={"kalkulisto_br": ["**/*.json", "**/*.js", "**/*.css", "**/*.csv", "**/*.txt"]},
)
