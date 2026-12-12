//! paygate: moves lamports only when, in the same transaction,
//! (1) the Ed25519 precompile verified a signature over record_hash,
//! (2) that signer has a valid, unexpired AttestedSignerAccount owned by the verifier program, and
//! (3) the payees and total match the task's allowlist PDA.
//! A record pays at most once (receipt PDA). Any failure returns a custom error and moves 0 lamports.

use solana_program::{
    account_info::AccountInfo, entrypoint::ProgramResult, msg, program::invoke, program::invoke_signed,
    program_error::ProgramError, pubkey::Pubkey, rent::Rent,
    sysvar::instructions::{load_current_index_checked, load_instruction_at_checked},
};
use solana_sdk_ids::{ed25519_program, sysvar};
use solana_system_interface::instruction as system_instruction;
use solana_sysvar::{clock::Clock, Sysvar};

#[cfg(not(feature = "no-entrypoint"))]
solana_program::entrypoint!(process_instruction);

/// The Solana Confidential Compute verifier that owns AttestedSignerAccount PDAs.
pub const VERIFIER_ID: Pubkey = Pubkey::from_str_const("JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi");
/// sha256("account:AttestedSignerAccountV2")[..8], from the verifier's state.rs.
pub const ATTESTED_SIGNER_DISCRIMINATOR: [u8; 8] = [43, 255, 114, 40, 233, 28, 127, 238];
pub const ATTESTED_SIGNER_SIZE: usize = 154;
const ALLOWLIST_SIZE: usize = 32 * 4 + 8; // task_id, shop, model_owner, data_owner, cap

#[repr(u32)]
#[derive(Debug, Clone, Copy)]
pub enum PayError {
    BadInstruction = 1,
    BadAllowlist = 2,
    WrongPayee = 3,
    OverCap = 4,
    NotAttested = 5,
    AttestationExpired = 6,
    NoSignature = 7,
    WrongSigner = 8,
    WrongMessage = 9,
    AlreadyPaid = 10,
}

fn fail(e: PayError) -> ProgramError {
    msg!("paygate error: {:?}", e);
    ProgramError::Custom(e as u32)
}

fn take<const N: usize>(d: &[u8], at: usize) -> Result<[u8; N], ProgramError> {
    d.get(at..at + N).and_then(|s| s.try_into().ok()).ok_or_else(|| fail(PayError::BadInstruction))
}

fn u64_at(d: &[u8], at: usize) -> Result<u64, ProgramError> {
    Ok(u64::from_le_bytes(take::<8>(d, at)?))
}

/// The verifier whose accounts we trust. The test-signer demo build trusts only itself.
fn verifier(program_id: &Pubkey) -> Pubkey {
    if cfg!(feature = "test-signer") { *program_id } else { VERIFIER_ID }
}

fn create_pda<'a>(
    payer: &AccountInfo<'a>, pda: &AccountInfo<'a>, space: usize, owner: &Pubkey, seeds: &[&[u8]],
) -> ProgramResult {
    let lamports = Rent::get()?.minimum_balance(space);
    invoke_signed(
        &system_instruction::create_account(payer.key, pda.key, lamports, space as u64, owner),
        &[payer.clone(), pda.clone()],
        &[seeds],
    )
}

pub fn process_instruction(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    match data.first() {
        Some(0) => init_allowlist(program_id, accounts, data),
        Some(1) => pay(program_id, accounts, data),
        #[cfg(feature = "test-signer")]
        Some(2) => register_test_signer(program_id, accounts, data),
        _ => Err(fail(PayError::BadInstruction)),
    }
}

/// 0 | task_id[32] | shop[32] | model_owner[32] | data_owner[32] | cap u64
/// accounts: payer (signer, w), allowlist PDA ["allowlist", task_id] (w), system program
fn init_allowlist(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    let [payer, allowlist, _system, ..] = accounts else { return Err(fail(PayError::BadInstruction)) };
    let body = data.get(1..1 + ALLOWLIST_SIZE).ok_or_else(|| fail(PayError::BadInstruction))?;
    let task_id = take::<32>(body, 0)?;
    let (expected, bump) = Pubkey::find_program_address(&[b"allowlist", &task_id], program_id);
    if *allowlist.key != expected || !payer.is_signer {
        return Err(fail(PayError::BadAllowlist));
    }
    create_pda(payer, allowlist, ALLOWLIST_SIZE, program_id, &[b"allowlist", &task_id, &[bump]])?;
    allowlist.try_borrow_mut_data()?.copy_from_slice(body);
    msg!("paygate allowlist {} set", allowlist.key);
    Ok(())
}

/// 1 | amounts [u64; 3] (shop, model_owner, data_owner) | record_hash[32]
/// accounts: payer (signer, w), allowlist, attested signer PDA, shop (w), model_owner (w), data_owner (w),
///           receipt PDA ["paid", record_hash] (w), instructions sysvar, system program
fn pay(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    let [payer, allowlist, attested, shop, model, owner, receipt, ixs, _system, ..] = accounts else {
        return Err(fail(PayError::BadInstruction));
    };
    let amounts = [u64_at(data, 1)?, u64_at(data, 9)?, u64_at(data, 17)?];
    let record_hash = take::<32>(data, 25)?;

    // (3) allowlist: ours, the right PDA, exact payees, total within cap.
    if allowlist.owner != program_id {
        return Err(fail(PayError::BadAllowlist));
    }
    let list = allowlist.try_borrow_data()?;
    let task_id = take::<32>(&list, 0)?;
    if Pubkey::find_program_address(&[b"allowlist", &task_id], program_id).0 != *allowlist.key {
        return Err(fail(PayError::BadAllowlist));
    }
    for (i, payee) in [shop, model, owner].iter().enumerate() {
        if payee.key.as_ref() != take::<32>(&list, 32 * (i + 1))? {
            return Err(fail(PayError::WrongPayee));
        }
    }
    let total = amounts.iter().try_fold(0u64, |a, x| a.checked_add(*x)).ok_or_else(|| fail(PayError::OverCap))?;
    if total > u64_at(&list, 128)? {
        return Err(fail(PayError::OverCap));
    }
    drop(list);

    // (2) attested signer: owned by the verifier, right layout, right PDA, not revoked or expired.
    let a = attested.try_borrow_data()?;
    if *attested.owner != verifier(program_id) || a.len() < ATTESTED_SIGNER_SIZE || a[0..8] != ATTESTED_SIGNER_DISCRIMINATOR {
        return Err(fail(PayError::NotAttested));
    }
    let signer = take::<32>(&a, 8)?;
    let pda = Pubkey::create_program_address(&[b"attested_signer_v2", &signer, &[a[145]]], &verifier(program_id))
        .map_err(|_| fail(PayError::NotAttested))?;
    if pda != *attested.key {
        return Err(fail(PayError::NotAttested));
    }
    let expires_slot = u64_at(&a, 137)?;
    let expires_ts = i64::from_le_bytes(take::<8>(&a, 146)?);
    let clock = Clock::get()?;
    if expires_slot == 0 || clock.slot > expires_slot || (expires_ts != 0 && clock.unix_timestamp >= expires_ts) {
        return Err(fail(PayError::AttestationExpired));
    }
    drop(a);

    // (1) an Ed25519 precompile instruction in this transaction verified signer's signature over record_hash.
    if *ixs.key != sysvar::instructions::ID {
        return Err(fail(PayError::BadInstruction));
    }
    let current = load_current_index_checked(ixs)?;
    let (mut ok, mut verdict) = (false, PayError::NoSignature);
    for i in 0..current {
        let ix = load_instruction_at_checked(i as usize, ixs)?;
        let d = &ix.data;
        // one signature, and every offset points inside this same instruction (u16::MAX)
        if ix.program_id != ed25519_program::ID || d.len() < 16 || d[0] != 1 {
            continue;
        }
        let o = |k: usize| u16::from_le_bytes([d[2 + 2 * k], d[3 + 2 * k]]) as usize;
        if o(1) != 0xffff || o(3) != 0xffff || o(6) != 0xffff {
            continue;
        }
        if d.get(o(2)..o(2) + 32) != Some(&signer[..]) {
            verdict = PayError::WrongSigner;
        } else if d.get(o(4)..o(4) + o(5)) != Some(&record_hash[..]) {
            verdict = PayError::WrongMessage;
        } else {
            ok = true;
            break;
        }
    }
    if !ok {
        return Err(fail(verdict));
    }

    // Each record pays once: the receipt PDA can only be created once.
    let (rpda, rbump) = Pubkey::find_program_address(&[b"paid", &record_hash], program_id);
    if *receipt.key != rpda || receipt.lamports() != 0 {
        return Err(fail(PayError::AlreadyPaid));
    }
    create_pda(payer, receipt, 32, program_id, &[b"paid", &record_hash, &[rbump]])?;
    receipt.try_borrow_mut_data()?.copy_from_slice(&signer);

    for (payee, amount) in [shop, model, owner].into_iter().zip(amounts) {
        if amount > 0 {
            invoke(&system_instruction::transfer(payer.key, payee.key, amount), &[payer.clone(), payee.clone()])?;
        }
    }
    msg!("paygate paid {} lamports for record {}", total, Pubkey::new_from_array(record_hash));
    Ok(())
}

/// Demo build only. 2 | signer_pubkey[32] | expires_slot u64. Writes an AttestedSignerAccount with the
/// verifier's layout at ["attested_signer_v2", signer] under this program. Production uses the TDX verifier's PDA.
/// accounts: payer (signer, w), attested PDA (w), system program
#[cfg(feature = "test-signer")]
fn register_test_signer(program_id: &Pubkey, accounts: &[AccountInfo], data: &[u8]) -> ProgramResult {
    let [payer, attested, _system, ..] = accounts else { return Err(fail(PayError::BadInstruction)) };
    let signer = take::<32>(data, 1)?;
    let expires_slot = u64_at(data, 33)?;
    let (pda, bump) = Pubkey::find_program_address(&[b"attested_signer_v2", &signer], program_id);
    if *attested.key != pda {
        return Err(fail(PayError::NotAttested));
    }
    create_pda(payer, attested, ATTESTED_SIGNER_SIZE, program_id, &[b"attested_signer_v2", &signer, &[bump]])?;
    let mut a = attested.try_borrow_mut_data()?;
    a[0..8].copy_from_slice(&ATTESTED_SIGNER_DISCRIMINATOR);
    a[8..40].copy_from_slice(&signer);
    a[137..145].copy_from_slice(&expires_slot.to_le_bytes());
    a[145] = bump;
    msg!("paygate TEST signer {} registered (demo build, not TDX)", Pubkey::new_from_array(signer));
    Ok(())
}
