// IntentLock's harness-side bridge to ComputeWorks_SolanaKit (vendored in ./vendor at ccee555, MIT / Apache-2.0).
// Only the harness runs this: it reads the wallet from INTENTLOCK_KEY, which the agent process never has.
// stdin: one JSON request; stdout: one JSON reply. Ops: address, pay, memo, inspect.
import {
  address, appendTransactionMessageInstruction, createTransactionMessage, getBase58Encoder, getBase64Encoder, pipe,
  setTransactionMessageFeePayerSigner, setTransactionMessageLifetimeUsingBlockhash, type TransactionPartialSigner,
} from '@solana/kit';
import { getAddMemoInstruction } from '@solana-program/memo';
import { getTransferSolInstruction } from '@solana-program/system';
import { readFileSync } from 'node:fs';
import {
  buildSolTransfer,
  confirmTransaction,
  createRpc,
  decodeWireTransaction,
  getSolBalance,
  loadKeypairFile,
  signTransaction,
  submitTransaction,
} from './vendor/solana/index.ts';
import { computeCommitment, getSlotHashNonce, hashCompiledAction, inspectTransaction } from './vendor/confidential-compute/index.ts';

const RPC_URL = process.env.INTENTLOCK_RPC ?? 'https://api.devnet.solana.com';
const SYSTEM_PROGRAM = address('11111111111111111111111111111111');
// SPL Memo v2, which every cluster has (the memo package's default is a newer program id that not all clusters run).
const MEMO_PROGRAM = address('MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr');
const hex = (b: Uint8Array) => Buffer.from(b).toString('hex');
const replacer = (_k: string, v: unknown) => (typeof v === 'bigint' ? v.toString() : v);

// The sealed machine's key (INTENTLOCK_SIGNER_URL): GET /pubkey, POST /sign {message_b64} -> {signature}, base58, with
// INTENTLOCK_SIGNER_TOKEN as a bearer token. The key is pinned (INTENTLOCK_SIGNER_PUBKEY); every signature is checked
// against it before the transaction is reported signed.
async function remoteSigner(url: string, pinned: string | undefined, token: string | undefined): Promise<TransactionPartialSigner> {
  if (!pinned) throw new Error("INTENTLOCK_SIGNER_PUBKEY must pin the sealed machine's key");
  if (!token) throw new Error('INTENTLOCK_SIGNER_TOKEN is required: no unauthenticated remote signing');
  const u = new URL(url);
  if (u.protocol !== 'https:' && !['127.0.0.1', 'localhost', '[::1]'].includes(u.hostname))
    throw new Error(`refusing to send a bearer token over ${u.protocol}// to ${u.hostname}: https, or loopback only`);
  const call = async (path: string, body?: unknown) => {
    const headers: Record<string, string> = { 'content-type': 'application/json', authorization: `Bearer ${token}` };
    const r = await fetch(url.replace(/\/$/, '') + path, body ? { method: 'POST', headers, body: JSON.stringify(body), redirect: 'error' } : { headers, redirect: 'error' });
    if (!r.ok) throw new Error(`signer ${path}: HTTP ${r.status} ${(await r.text()).slice(0, 200)}`);
    return r.json();
  };
  const served = (await call('/pubkey')).pubkey;
  if (served !== pinned) throw new Error(`the signer serves ${served}, not the pinned ${pinned}`);
  const signer = address(pinned);
  const key = await crypto.subtle.importKey('raw', getBase58Encoder().encode(pinned) as Uint8Array<ArrayBuffer>, 'Ed25519', false, ['verify']);
  return {
    address: signer,
    signTransactions: (txs) => Promise.all(txs.map(async (tx) => {
      const { signature } = await call('/sign', { message_b64: Buffer.from(tx.messageBytes).toString('base64') });
      const sig = getBase58Encoder().encode(signature) as Uint8Array<ArrayBuffer>;
      if (!(await crypto.subtle.verify('Ed25519', key, sig, tx.messageBytes as Uint8Array<ArrayBuffer>)))
        throw new Error('the signer returned a signature that does not verify against the pinned key');
      return Object.freeze({ [signer]: sig as never });
    })),
  };
}

async function main(): Promise<unknown> {
  const req = JSON.parse(readFileSync(0, 'utf8'));
  const rpc = createRpc(RPC_URL);
  if (req.op === 'inspect') return inspectTransaction(rpc, req.tx);
  const keyPath = process.env.INTENTLOCK_KEY;
  if (!keyPath && !process.env.INTENTLOCK_SIGNER_URL) throw new Error('INTENTLOCK_KEY is not set: only the harness holds the wallet');
  const signer = process.env.INTENTLOCK_SIGNER_URL ? await remoteSigner(process.env.INTENTLOCK_SIGNER_URL, process.env.INTENTLOCK_SIGNER_PUBKEY, process.env.INTENTLOCK_SIGNER_TOKEN) : await loadKeypairFile(keyPath!);
  if (req.op === 'address') return { address: signer.address, lamports: (await getSolBalance(rpc, signer.address)) };
  // A payment carries its decision record's hash as a memo in the same transaction, so the transfer and the signed
  // decision that allowed it land (or fail) together; the memo lists the signer, so the Memo program logs who approved it.
  // A split payment (req.legs: [{to, lamports}]) is one transaction: the first leg builds it, the others append to it.
  const legs: { to: string; lamports: number }[] = req.legs ?? [{ to: req.to, lamports: req.lamports }];
  const memoIx = getAddMemoInstruction({ memo: String(req.memo), signers: [signer] }, { programAddress: MEMO_PROGRAM });
  const { value: blockhash } = await rpc.getLatestBlockhash({ commitment: 'confirmed' }).send();
  let transfer = req.op === 'pay' ? await buildSolTransfer(rpc, signer, legs[0].to, String(legs[0].lamports)) : null;
  for (const leg of req.op === 'pay' ? legs.slice(1) : [])
    transfer = appendTransactionMessageInstruction(getTransferSolInstruction({ source: signer, destination: address(leg.to), amount: BigInt(leg.lamports) }), transfer!);
  const message = transfer
    ? (req.memo ? appendTransactionMessageInstruction(memoIx, transfer) : transfer)
    : pipe(createTransactionMessage({ version: 0 }), (m) => setTransactionMessageFeePayerSigner(signer, m),
        (m) => setTransactionMessageLifetimeUsingBlockhash(blockhash, m), (m) => appendTransactionMessageInstruction(memoIx, m));
  const signed = await signTransaction(message);
  // The commitment a Mode B attestation would bind for this exact action: SHA-256(slot hash || action hash || program).
  // The kit's README says no attested signer exists on devnet today, so it is shown, not attested.
  const decoded = decodeWireTransaction(new Uint8Array(getBase64Encoder().encode(signed.wireBase64)));
  const nonce = await getSlotHashNonce(rpc);
  const program = req.op === 'pay' ? SYSTEM_PROGRAM : address('MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr');
  const actionHash = hashCompiledAction(decoded.message, 0);
  const commitment = { slot: nonce.slot, slot_hash: hex(nonce.slotHash), action_hash: hex(actionHash),
    commitment: hex(computeCommitment(nonce.slotHash, actionHash, program)), program, attested: false };
  if (req.dry) return { signature: signed.signature, commitment };
  const tx = await submitTransaction(rpc, signed);
  const confirmation = await confirmTransaction(rpc, signed);
  const cluster = RPC_URL === 'https://api.devnet.solana.com' ? 'cluster=devnet' : `cluster=custom&customUrl=${encodeURIComponent(RPC_URL)}`;
  return { tx, confirmation, url: `https://explorer.solana.com/tx/${tx}?${cluster}`, commitment };
}

main().then(
  (out) => process.stdout.write(JSON.stringify({ ok: true, ...(out as object) }, replacer) + '\n'),
  (e) => { process.stdout.write(JSON.stringify({ ok: false, error: String(e?.message ?? e).slice(0, 300) }) + '\n'); process.exitCode = 1; },
);
