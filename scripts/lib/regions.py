"""AWS region and CloudFront edge code dictionaries used for usage-type
normalization. Kept as plain sets for fast membership tests.

Sources (manually curated, occasionally refresh):
- AWS region codes: https://docs.aws.amazon.com/general/latest/gr/rande.html
- CloudFront pricing regions: https://aws.amazon.com/cloudfront/pricing/
- Local Zones / Wavelength: https://docs.aws.amazon.com/local-zones/, /wavelength/
"""

# Compact region codes that appear as usage-type prefixes.
# Format AWS uses: first 2-4 letters of region + numeric, uppercase.
AWS_REGION_CODES = {
    # US
    "USE1", "USE2", "USW1", "USW2", "UGW1", "UGE1",  # GovCloud
    # Canada
    "CAN1", "CAW1",
    # South America
    "SAE1",
    # Europe
    "EU", "EUC1", "EUC2", "EUW1", "EUW2", "EUW3", "EUN1", "EUS1", "EUS2",
    # Asia Pacific
    "APN1", "APN2", "APN3", "APS1", "APS2", "APS3", "APS4", "APS5", "APS6", "APS7",
    "APE1", "APSE1", "APSE2", "APSE3", "APSE4", "APSE5",
    # Middle East / Africa
    "MES1", "MEC1", "AFS1",
    # Israel
    "ILC1",
}

# CloudFront edge-location pricing regions (1-2 letter codes used in
# *-DataTransfer-Out-Bytes, *-Requests-Tier2-HTTPS, etc.).
CLOUDFRONT_REGION_CODES = {
    "US", "EU", "AP", "SA", "CA", "IN", "AU", "JP", "KR", "ZA", "ME", "TW", "HK",
}

# All region tokens combined (used by skeleton replacement).
ALL_REGION_TOKENS = AWS_REGION_CODES | CLOUDFRONT_REGION_CODES


def is_region_token(tok: str) -> bool:
    return tok in ALL_REGION_TOKENS


# Lightweight servicecode → docs URL map for the most common services.
# Keys match AWS Price List `servicecode` attribute.
SERVICE_DOC_URLS = {
    "AmazonS3": "https://docs.aws.amazon.com/AmazonS3/latest/userguide/aws-usage-report-understand.html",
    "AmazonEC2": "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/billing.html",
    "AmazonCloudFront": "https://aws.amazon.com/cloudfront/pricing/",
    "AmazonRDS": "https://aws.amazon.com/rds/pricing/",
    "AmazonECS": "https://aws.amazon.com/fargate/pricing/",
    "AmazonEKS": "https://aws.amazon.com/eks/pricing/",
    "AWSLambda": "https://aws.amazon.com/lambda/pricing/",
    "AmazonDynamoDB": "https://aws.amazon.com/dynamodb/pricing/",
    "AmazonSNS": "https://aws.amazon.com/sns/pricing/",
    "AmazonSQS": "https://aws.amazon.com/sqs/pricing/",
    "AmazonKinesis": "https://aws.amazon.com/kinesis/data-streams/pricing/",
    "AmazonCloudWatch": "https://aws.amazon.com/cloudwatch/pricing/",
    "AWSCloudTrail": "https://aws.amazon.com/cloudtrail/pricing/",
    "AmazonRoute53": "https://aws.amazon.com/route53/pricing/",
    "AmazonVPC": "https://aws.amazon.com/vpc/pricing/",
    "AWSDataTransfer": "https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html",
    "AmazonAPIGateway": "https://aws.amazon.com/api-gateway/pricing/",
    "AWSGlue": "https://aws.amazon.com/glue/pricing/",
    "AmazonAthena": "https://aws.amazon.com/athena/pricing/",
    "AmazonElastiCache": "https://aws.amazon.com/elasticache/pricing/",
    "AmazonES": "https://aws.amazon.com/opensearch-service/pricing/",
    "AmazonOpenSearchService": "https://aws.amazon.com/opensearch-service/pricing/",
    "AmazonBedrock": "https://aws.amazon.com/bedrock/pricing/",
    "AmazonSageMaker": "https://aws.amazon.com/sagemaker/pricing/",
}


def doc_url_for(servicecode: str) -> str:
    return SERVICE_DOC_URLS.get(
        servicecode,
        "https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html",
    )
