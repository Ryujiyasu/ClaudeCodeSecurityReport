use tfhe::prelude::*;
use tfhe::{generate_keys, set_server_key, ConfigBuilder, FheUint32};
use std::time::Instant;

fn main() {
    println!("=== FHE Feasibility Benchmark (TFHE-rs) ===");
    println!("Goal: Measure real FHE cost for Scope3-like aggregation");
    println!("Then estimate FHE+ZKP cost using ZHE paper's 30x overhead\n");

    // --- Setup ---
    let setup_start = Instant::now();
    let config = ConfigBuilder::default().build();
    let (client_key, server_key) = generate_keys(config);
    set_server_key(server_key);
    let setup_time = setup_start.elapsed();
    println!("[Setup] Key generation: {:?}", setup_time);

    // CO2 values as fixed-point: multiply by 100 to keep 2 decimal places
    // e.g., 150.25 tons -> 15025
    let num_companies: usize = 10; // start small, FHE is slow
    let co2_values: Vec<u32> = (0..num_companies)
        .map(|i| 10000 + (i as u32) * 50) // 100.00, 100.50, 101.00, ...
        .collect();

    // --- Encrypt ---
    let enc_start = Instant::now();
    let encrypted: Vec<FheUint32> = co2_values
        .iter()
        .map(|&v| FheUint32::encrypt(v, &client_key))
        .collect();
    let enc_time = enc_start.elapsed();
    println!(
        "[Encrypt] {} values: {:?} ({:.0} ms/value)",
        num_companies,
        enc_time,
        enc_time.as_millis() as f64 / num_companies as f64
    );

    // --- Homomorphic addition: sum all ---
    let add_start = Instant::now();
    let mut sum_ct = encrypted[0].clone();
    for ct in &encrypted[1..] {
        sum_ct = &sum_ct + ct;
    }
    let add_time = add_start.elapsed();
    println!(
        "[HE Add] Sum {} ciphertexts: {:?} ({:.0} ms/add)",
        num_companies,
        add_time,
        add_time.as_millis() as f64 / (num_companies - 1) as f64
    );

    // --- Decrypt and verify ---
    let dec_start = Instant::now();
    let result: u32 = sum_ct.decrypt(&client_key);
    let dec_time = dec_start.elapsed();

    let expected_sum: u32 = co2_values.iter().sum();
    let error = (result as i64 - expected_sum as i64).abs();
    println!(
        "[Decrypt] {:?} | Expected: {} ({:.2} tons), Got: {} ({:.2} tons), Error: {}",
        dec_time,
        expected_sum,
        expected_sum as f64 / 100.0,
        result,
        result as f64 / 100.0,
        error
    );

    // --- Total FHE time ---
    let total_fhe = enc_time + add_time + dec_time;
    println!("\n--- Summary (for {} companies) ---", num_companies);
    println!("Total FHE time: {:?}", total_fhe);
    println!("  Encrypt:  {:?}", enc_time);
    println!("  Add(x{}): {:?}", num_companies - 1, add_time);
    println!("  Decrypt:  {:?}", dec_time);

    // --- Extrapolate to 1000 companies ---
    let per_add_ms = add_time.as_millis() as f64 / (num_companies - 1) as f64;
    let per_enc_ms = enc_time.as_millis() as f64 / num_companies as f64;
    let ext_1000 = per_enc_ms * 1000.0 + per_add_ms * 999.0 + dec_time.as_millis() as f64;
    println!("\n--- Extrapolation to 1000 companies ---");
    println!("Estimated FHE total for 1000 companies: {:.1} seconds", ext_1000 / 1000.0);

    // --- ZKP overhead estimate ---
    let zkp_estimate_secs = (ext_1000 / 1000.0) * 30.0;
    println!("\n--- ZKP Overhead Estimate (ZHE paper: 30x) ---");
    println!("Estimated FHE + ZKP total: {:.1} seconds", zkp_estimate_secs);
    println!("                         = {:.1} minutes", zkp_estimate_secs / 60.0);
    println!("                         = {:.2} hours", zkp_estimate_secs / 3600.0);

    let one_day_secs: f64 = 86400.0;
    if zkp_estimate_secs < one_day_secs {
        println!("\n>> FEASIBLE: 1000 companies within 1 day budget");
    } else {
        println!("\n>> NOT FEASIBLE: exceeds 1 day budget ({:.1}x over)", zkp_estimate_secs / one_day_secs);
    }
}
