"""Synthetic local receipts; no original ontology or owner data required."""
import copy
import hashlib
import json
import pathlib
import tempfile
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from atlas1728 import address, from_ordinal, scope_role, digest, assemble_merkle, merkle_proof, SourceContractError
from verify_receipts import verify


def rows():
    result=[]
    for i in range(1728):
        h,s,n=from_ordinal(i)
        result.append({'ordinal':i,'canonical':address(h,s,n),'taskId':f'AF1728-{i+1:04d}',
                       'houseId':f'H{h:02d}','sphereId':f'H{h:02d}.S{s:02d}', 'role':scope_role(s)})
    return result


def manifest(orders):
    orders=copy.deepcopy(orders)
    for order in orders:
        order['workOrderSha256']=digest(order,'atlas.foundry.workorder/v1')
    leaves=[o['workOrderSha256'] for o in orders]
    root,_=assemble_merkle(leaves)
    # Build each layer once; preserve the upstream odd-leaf duplication convention.
    layers=[[bytes.fromhex(x) for x in leaves]]
    while len(layers[-1])>1:
        layer=layers[-1]
        if len(layer)%2: layer=layer+[layer[-1]]
        layers[-1]=layer
        layers.append([hashlib.sha256(b'atlas.merkle.v1\x00'+layer[j]+layer[j+1]).digest()
                       for j in range(0,len(layer),2)])
    if layers[-1][0].hex()!=root: raise AssertionError("independent tree root drift")
    proofs=[]
    for i,order in enumerate(orders):
        pos=i; proof=[]
        for layer in layers[:-1]:
            sibling=pos^1
            proof.append({'siblingSha256':layer[sibling].hex(),'side':'L' if sibling<pos else 'R'})
            pos//=2
        if i in (0,95,96,143,144,1727):
            if proof!=merkle_proof(leaves,i): raise AssertionError("proof generator drift")
        proofs.append({'canonical':order['canonical'],'taskId':order['taskId'],
                       'leafSha256':leaves[i],'proof':proof})
    return {'orders':orders,'workOrderMerkleRoot':root},{'proofs':proofs,'root':root},{'workOrderMerkleRoot':root}


class ReceiptPositions(unittest.TestCase):
    def run_verify(self, orders, alter=None):
        data=manifest(orders)
        if alter: alter(data)
        with tempfile.TemporaryDirectory() as directory:
            paths=[pathlib.Path(directory)/f'{i}.json' for i in range(3)]
            for p,v in zip(paths,data): p.write_text(json.dumps(v),encoding='utf-8')
            return verify(*paths)

    def test_full_canonical_coverage(self):
        result=self.run_verify(rows())
        self.assertEqual(result['workOrders'],1728)
        self.assertEqual(result['leafProofsChecked'],1728)
        self.assertEqual(result['status'],'PASS_LOCAL_HASH_CHAIN_ONLY')
        self.assertFalse(result['hostSignerVerified'])
        self.assertFalse(result['issuerAuthenticated'])
        self.assertEqual(result['semanticAcceptance'],0)

    def test_duplicate_hsn_with_rebuilt_hashes(self):
        orders=rows(); orders[1727]=copy.deepcopy(orders[0])
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_permuted_positions_with_rebuilt_hashes(self):
        orders=rows(); orders[0],orders[1727]=orders[1727],orders[0]
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_wrong_task_id_with_rebuilt_hashes(self):
        orders=rows(); orders[100]['taskId']='AF1728-0001'
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_boolean_ordinal_with_rebuilt_hashes(self):
        orders=rows(); orders[1]['ordinal']=True
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_wrong_canonical_with_rebuilt_hashes(self):
        orders=rows(); orders[1]['canonical']='H00.S01.N02'
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_wrong_house_with_rebuilt_hashes(self):
        orders=rows(); orders[144]['houseId']='H01'
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_wrong_sphere_with_rebuilt_hashes(self):
        orders=rows(); orders[12]['sphereId']='H01.S01'
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_method_role_drift_with_rebuilt_hashes(self):
        orders=rows(); orders[84]['role']='DOMAIN_SPECIALIZATION'
        with self.assertRaises(SourceContractError): self.run_verify(orders)

    def test_existing_hash_tamper_rejection(self):
        def alter(data): data[0]['orders'][0]['role']='tampered'
        with self.assertRaises(SourceContractError): self.run_verify(rows(),alter)

    def test_existing_proof_tamper_rejection(self):
        def alter(data): data[1]['proofs'][0]['proof'][0]['siblingSha256']='0'*64
        with self.assertRaises(SourceContractError): self.run_verify(rows(),alter)

if __name__=='__main__': unittest.main()
