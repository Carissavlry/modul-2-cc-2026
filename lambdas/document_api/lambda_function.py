import os, json, logging
import boto3
from botocore.exceptions import ClientError
from decimal import Decimal
log = logging.getLogger(__name__)
log.setLevel(logging.INFO)
def response(code, body):
    return {'statusCode': code, 'headers': {'Content-Type':'application/json', 'Access-Control-Allow-Origin':os.environ['ALLOWED_ORIGIN'], 'Vary':'Origin', 'Access-Control-Allow-Methods':'GET,POST,OPTIONS', 'Access-Control-Allow-Headers':'Content-Type'}, 'body':json.dumps(body, default=lambda x: int(x) if isinstance(x, Decimal) else str(x))}
def body(event):
    value=json.loads(event.get('body') or '{}')
    if not isinstance(value,dict): raise ValueError('Expected JSON object')
    return value
def table(): return boto3.resource('dynamodb').Table(os.environ['REFERRAL_TABLE'])
def read(rid): return table().get_item(Key={'referral_id':rid},ConsistentRead=True).get('Item')

import uuid
from botocore.config import Config
TYPES={'application/pdf':'.pdf','image/png':'.png','image/jpeg':'.jpg'}
def lambda_handler(event, context):
    try:
        method=event.get('httpMethod'); resource=event.get('resource'); s3=boto3.client('s3',config=Config(signature_version='s3v4',s3={'addressing_style':'virtual'})); bucket=os.environ['DOCUMENT_BUCKET']; expiry=int(os.environ.get('PRESIGNED_EXPIRATION','300'))
        if resource=='/documents/upload-url' and method=='POST':
            data=body(event); rid=data.get('referral_id'); mime=data.get('content_type'); item=read(rid) if rid else None
            if not item: return response(404,{'error':'Referral not found'})
            if item['status']!='PENDING': return response(409,{'error':'Referral is no longer pending'})
            if mime not in TYPES: raise ValueError('Unsupported file type')
            key='referrals/'+rid+'/'+str(uuid.uuid4())+TYPES[mime]
            upload=s3.generate_presigned_post(bucket,key,Fields={'Content-Type':mime},Conditions=[{'Content-Type':mime},['content-length-range',1,5*1024*1024]],ExpiresIn=expiry)
            table().update_item(Key={'referral_id':rid},UpdateExpression='SET document_key=:k',ConditionExpression='#s=:p',ExpressionAttributeNames={'#s':'status'},ExpressionAttributeValues={':k':key,':p':'PENDING'})
            return response(200,{'upload':upload,'document_key':key})
        if resource=='/documents/download-url' and method=='GET':
            rid=(event.get('queryStringParameters') or {}).get('referral_id'); item=read(rid) if rid else None
            if not item or not item.get('document_key'): return response(404,{'error':'Document not found'})
            key=item['document_key']; s3.head_object(Bucket=bucket,Key=key)
            return response(200,{'url':s3.generate_presigned_url('get_object',Params={'Bucket':bucket,'Key':key,'ResponseContentDisposition':'attachment'},ExpiresIn=expiry)})
        return response(404,{'error':'Route not found'})
    except (ValueError,TypeError,KeyError) as e: return response(400,{'error':str(e)})
    except ClientError as e:
        if e.response['Error']['Code']=='ConditionalCheckFailedException': return response(409,{'error':'Referral state changed'})
        if e.response['Error']['Code'] in ('404','NoSuchKey','NotFound'): return response(404,{'error':'Document not found'})
        log.exception('AWS request failed'); return response(500,{'error':'Service request failed'})
