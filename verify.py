"""Hit the real upload/review routes with each fixture and a fresh SQLite file."""
import tempfile
from pathlib import Path
import io
import app
expected=['green','red','red','amber','green','amber','red','amber']
with tempfile.TemporaryDirectory() as tmp:
    app.DB=str(Path(tmp)/'demo.sqlite3')
    client=app.app.test_client()
    outcomes=[]
    for path,level in zip(sorted(app.EXAMPLES.iterdir()),expected,strict=True):
        response=client.post('/extract',data={'invoice':(io.BytesIO(path.read_bytes()),path.name)})
        assert response.status_code == 200, response.get_json()
        result=response.get_json()
        assert result['level']==level,(path.name,result)
        assert result['data']['currency']=='USD' and 'Currency: USD' in result['text'], (path.name, result['text'])
        outcomes.append(result)
        print(path.name, result['level'], result['issues'], result['data']['total'])
    assert outcomes[1]['prior']['currency']=='USD' and outcomes[1]['prior']['demo_paid'] and outcomes[1]['prior']['number']=='CHAIRS-220'
    assert 'difference $80.00' in outcomes[2]['issues'][0]
    assert len(outcomes[4]['previews'])==len(outcomes[4]['data']['items'])==2
    assert 'difference $0.02' in outcomes[7]['issues'][0]
    def review(result,confirmed=True, token=None):
        return client.post('/review',json={'data':result['data'],'token':result['token'] if token is None else token,'record':True,'confirmed':confirmed})
    assert review(outcomes[1]).status_code==409
    assert review(outcomes[0], False).status_code==409
    assert review(outcomes[0],token='bad').status_code==400
    assert review(outcomes[0]).get_json()['recorded'] is True
    assert review(outcomes[0]).get_json()['level']=='red'
    assert client.post('/extract',data={'invoice':(io.BytesIO(b'invalid'),'fake.jpg')}).status_code==400
    with app.connect() as ledger:
        assert ledger.execute('SELECT count(*) FROM register').fetchone()[0]==5
    digital=app.read_document((app.EXAMPLES/'01-clean-digital.pdf').read_bytes())[0]
    inferred=app.extract(digital.replace('Currency: USD',''))
    explicit=app.extract(digital.replace('Currency: USD','Currency: CAD'))
    mixed=app.extract(digital.replace('Currency: USD','').replace('Tax: $','Tax: €'))
    assert inferred['currency']=='USD' and 'presumed currency' in ' '.join(inferred['source_flags'])
    assert explicit['currency']=='CAD' and not explicit['source_flags']
    assert not mixed['currency'] and 'Mixed currency' in ' '.join(mixed['source_flags'])
    with app.connect() as ledger:
        assert app.evaluate(inferred,ledger)[0]['level']=='red'  # Clean invoice was already recorded.
        unseen=dict(inferred,number='NEW-USD-INVOICE')
        assert app.evaluate(unseen,ledger)[0]['level']=='amber'   # Presumption needs review.
    print('8 fixture uploads and review/validation controls passed.')
