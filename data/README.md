# Study datasets

Synthetic CSV files for the pandas import workflows. Every value is fictitious: product names,
manufacturers, registration numbers, EANs, and prices do not refer to real products. Never add real
personal data, prescriptions, or credentials.

| File | Owning context | Purpose |
| --- | --- | --- |
| [samples/catalog_products.csv](samples/catalog_products.csv) | catalog, pricing | Products, medication attributes, and PMC test data |
| [samples/inventory_batches.csv](samples/inventory_batches.csv) | inventory | Stock batches with expiry dates for FEFO scenarios |

The directory is mounted read-only at `/data` in the backend containers. Import code lives in
`backend/bemfarma/data_imports/`: it profiles and validates rows with pandas, reports invalid rows,
and hands validated records to the owning context's public `services.py` commands. No import
pipeline or command is implemented yet.
