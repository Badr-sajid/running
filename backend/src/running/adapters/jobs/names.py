"""Names and settings of the tasks the worker runs (AD-6), shared by both sides."""

NAMESPACE = "running"
SYNC = f"{NAMESPACE}:sync"
IMPORT_BATCH = f"{NAMESPACE}:import_batch"
BACKUP = f"{NAMESPACE}:backup"  # also every night, on its own (story 4.14)

LAKE_QUEUE = "lake"
LAKE_LOCK = "lake"  # one lake writer at a time
SYNC_PRIORITY = 10  # a new run before old batches (higher first)
BATCH_PRIORITY = 0

GENERATE_PLAN = f"{NAMESPACE}:generate_plan"
PUBLISH = f"{NAMESPACE}:publish"
FEEDBACK = f"{NAMESPACE}:feedback"
AI_EDIT = f"{NAMESPACE}:ai_edit"  # story 6.7
INTERACTIVE_QUEUE = "interactive"  # never waits behind a lake job (AD-6)
PUBLISH_LOCK = "publish"  # one writer to intervals.icu at a time (AD-5)
