# MediFlow — Participant Starter
LKS Cloud Computing 2027 | City Level | Module 03 — Serverless Application Deployment

Use the accompanying six-hour English competition module as the authoritative deployment specification. Use the `medi-` prefix for AWS resource names. The API stage and Amplify branch are `production`; the DynamoDB index is `StatusIndex`. This package contains complete application source, prepacked Lambda ZIP files and sample synthetic data. There are no intentionally defective files, IaC templates, solutions or judge validators.

## Application contract
- Python 3.12; handler `lambda_function.lambda_handler`; AWS SDK boto3 supplied by Lambda runtime.
- `referral_api`: REFERRAL_TABLE, DOCUMENT_BUCKET, QUEUE_URL, ALLOWED_ORIGIN.
- `document_api`: REFERRAL_TABLE, DOCUMENT_BUCKET, PRESIGNED_EXPIRATION=300, ALLOWED_ORIGIN.
- `referral_worker`: REFERRAL_TABLE, DOCUMENT_BUCKET, TOPIC_ARN.
- `AWS_REGION` is supplied by Lambda; do not manually set reserved environment variables.
- REST API Lambda proxy integration; event `resource` must match the exact route templates in the module. OPTIONS methods are configured in API Gateway; the supplied functions return CORS headers for actual responses.
- Use both private subnets for all three functions. S3 and DynamoDB use gateway endpoints; SQS/SNS API calls require NAT egress in this design.
- Amplify: upload the CONTENTS of frontend/ as a ZIP, with index.html at archive root. Set API_BASE_URL in config.js to the deployed stage URL. After the Amplify URL is known, configure exact origin (scheme + hostname, no trailing slash) in both API Lambda environment variables, API Gateway OPTIONS/Gateway Responses and S3 CORS. Redeploy API stage after changes. Re-upload the frontend archive if config.js changes.
- DynamoDB key referral_id (String); StatusIndex: status (String), created_at (String), ALL projection. TTL expires_at.
- S3 upload uses a presigned POST (form fields + file), not PUT; download uses presigned GET. S3 object privacy is not application authentication. The demo API is public and intended ONLY for synthetic records in isolated competition accounts. Do not enter real patient data or credentials.
- SQS event source mapping batch size 1; worker errors are raised so Lambda retries and SQS redrive can occur. SNS Standard delivery is at least once; duplicate notifications are possible on retries. A queued referral can be resubmitted if queue delivery failed.

## Local preview
Run `python3 -m http.server 8080 --directory frontend` to view the UI. Live API calls require a configured AWS deployment and matching CORS origin; there is no mock success mode.

## Files
`lambdas/*/*.zip`: upload-ready Lambda packages. `frontend/`: static application; `frontend.zip`: initial bundle, regenerate after editing config.js. `samples/`: sample request and synthetic document. No AWS credentials are included.

## Verification
Use the module's functional tests: create a synthetic referral, upload a document, submit, refresh until approved, filter by status, download and check the SNS notification. Confirm anonymous object access is denied. Do not alter application business logic.
