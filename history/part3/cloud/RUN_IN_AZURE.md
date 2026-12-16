# Preferred cloud execution: one script

**For the assignment, use** `AZ_RESOURCE_GROUP=... AZ_ML_WORKSPACE=... bash handoff/02_RUN_AZURE.sh` **from the package root.** That runs the saved SVM and technician-note models on Azure ML compute, recomputes the exploratory holdout metrics, reproduces the Jaccard retrieval baseline, downloads the analytics CSV/JSON files, and records the job ID, status, and logs. The full 16-candidate XGBoost benchmark below is an **optional rerun**, not the default handoff; it consumes more compute and is not needed to validate the already-selected model.

---

# Azure execution handoff (requires team access)

Part II already stored raw datasets and documents in private Blob Storage. Part III adds
*compute*, rather than calling storage-only processing "cloud analytics."

1. Sign in to the team's Azure subscription (`az login`), with the right role permissions.
2. Provision or select an Azure Machine Learning workspace and a small CPU compute cluster named `cpu-cluster`.
3. Install the Azure ML extension (`az extension add -n ml`) if not available.
4. From the `cloud/` folder, submit `az ml job create -f azure_ml_job.yml --resource-group <YOUR_RG> --workspace-name <YOUR_WORKSPACE>`.
5. Verify the completed Azure ML job in the portal, inspect its logs, and export the produced metrics and model artifact.
6. If desired, use Azure Blob Storage `analytics/` to retain the model metrics, predictions, and validation report; keep the container private.
7. Add a dated screenshot of the completed Azure ML job and the artifact blob inventory to the final report, distinguishing those from pre-existing Part II Azure storage screenshots.

**This job was not launched as part of the local prototype.** No Azure credentials
or compute were provided. Running on a local computer is not evidence of satisfying
Part III's cloud analytics execution requirement.
