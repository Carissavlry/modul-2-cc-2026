import os, json, logging
import boto3
from botocore.exceptions import ClientError
log=logging.getLogger(__name__); log.setLevel(logging.INFO)
def lambda_handler(event, context):
    table=boto3.resource('dynamodb').Table(os.environ['REFERRAL_TABLE']); s3=boto3.client('s3'); sns=boto3.client('sns')
    for record in event['Records']:
        rid=json.loads(record['body'])['referral_id']
        item=table.get_item(Key={'referral_id':rid},ConsistentRead=True).get('Item')
        if not item: raise ValueError('Unknown referral')
        if item['status'] in ('APPROVED','REJECTED') and item.get('notified'): continue
        if item['status']=='QUEUED':
            try:
                obj=s3.head_object(Bucket=os.environ['DOCUMENT_BUCKET'],Key=item['document_key'])
                valid=0<obj['ContentLength']<=5*1024*1024 and obj.get('ContentType') in ('application/pdf','image/png','image/jpeg')
            except ClientError as e:
                if e.response['Error']['Code'] not in ('404','NoSuchKey','NotFound'): raise
                valid=False
            result='APPROVED' if valid else 'REJECTED'
            try: table.update_item(Key={'referral_id':rid},UpdateExpression='SET #s=:r',ConditionExpression='#s=:q',ExpressionAttributeNames={'#s':'status'},ExpressionAttributeValues={':r':result,':q':'QUEUED'})
            except ClientError as e:
                if e.response['Error']['Code']!='ConditionalCheckFailedException': raise
                raise RuntimeError('Concurrent processing; retry')
        elif item['status'] in ('APPROVED','REJECTED'): result=item['status']
        else: raise ValueError('Referral is not queued')
        sns.publish(TopicArn=os.environ['TOPIC_ARN'],Subject='MediFlow referral update',Message=json.dumps({'referral_id':rid,'status':result}))
        table.update_item(Key={'referral_id':rid},UpdateExpression='SET notified=:yes',ExpressionAttributeValues={':yes':True})
        log.info('Processed referral %s: %s',rid,result)
    return {'processed':len(event['Records'])}
