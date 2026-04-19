#!/usr/bin/env python3
"""
Extract CSV Data and Convert to C Array Format

This script reads the processed_1min_residential3_training.csv file
and generates C-compatible arrays for embedding in Arduino code.

Usage:
    python3 extract_csv_data.py --normal 100 --anomaly 100 --output arrays.h

The output can be used directly in the Arduino code.
"""

import csv
import argparse
import os
from pathlib import Path

def extract_data_from_csv(csv_path, normal_count=100, anomaly_count=100):
    """
    Extract pv_power and load_power from CSV, separating normal and anomaly data.
    
    Args:
        csv_path: Path to the CSV file
        normal_count: Number of normal data points to extract
        anomaly_count: Number of anomaly data points to extract
    
    Returns:
        Tuple of (normal_solar, anomaly_solar, normal_load, anomaly_load)
    """
    
    normal_pv = []
    normal_load = []
    anomaly_pv = []
    anomaly_load = []
    
    try:
        with open(csv_path, 'r') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row in reader:
                try:
                    pv = float(row['pv_power'])
                    load = float(row['load_power'])
                    label = row['label_name'].strip()
                    
                    # Classify as normal or anomaly
                    is_normal = (label == 'grid_dependent')
                    
                    if is_normal and len(normal_pv) < normal_count:
                        normal_pv.append(pv)
                        normal_load.append(load)
                    elif not is_normal and len(anomaly_pv) < anomaly_count:
                        anomaly_pv.append(pv)
                        anomaly_load.append(load)
                    
                    # Stop if we have enough data
                    if (len(normal_pv) >= normal_count and 
                        len(anomaly_pv) >= anomaly_count):
                        break
                        
                except (ValueError, KeyError) as e:
                    continue
        
        print(f"✓ Extracted {len(normal_pv)} normal solar samples")
        print(f"✓ Extracted {len(anomaly_pv)} anomaly solar samples")
        print(f"✓ Extracted {len(normal_load)} normal load samples")
        print(f"✓ Extracted {len(anomaly_load)} anomaly load samples")
        
        return (normal_pv, anomaly_pv, normal_load, anomaly_load)
    
    except FileNotFoundError:
        print(f"❌ Error: CSV file not found at {csv_path}")
        return None

def generate_c_array(data, array_name, data_format="float"):
    """
    Generate C array declaration from Python list.
    
    Args:
        data: List of numerical values
        array_name: Name for the C array
        data_format: Data type (float, int, etc.)
    
    Returns:
        String containing C array declaration
    """
    
    lines = []
    lines.append(f"const {data_format} {array_name}[] = {{")
    
    # Write values in groups of 10 per line
    for i in range(0, len(data), 10):
        chunk = data[i:i+10]
        values = ", ".join(f"{v:.3f}" for v in chunk)
        if i + 10 < len(data):
            lines.append(f"  {values},")
        else:
            lines.append(f"  {values}")
    
    lines.append("};")
    lines.append(f"const int {array_name}Size = sizeof({array_name}) / sizeof({array_name}[0]);")
    lines.append("")
    
    return "\n".join(lines)

def generate_header_file(normal_solar, anomaly_solar, normal_load, anomaly_load, output_path):
    """
    Generate C header file with all arrays.
    
    Args:
        normal_solar: List of normal solar values
        anomaly_solar: List of anomaly solar values
        normal_load: List of normal load values
        anomaly_load: List of anomaly load values
        output_path: Path to write the header file
    """
    
    content = []
    content.append("/*")
    content.append(" * Generated C Arrays from CSV Data")
    content.append(" * Use these arrays in your Arduino code")
    content.append(" */")
    content.append("")
    
    # NORMAL SOLAR DATA
    content.append("// ============================================================================")
    content.append("// NORMAL SOLAR/PV POWER DATA")
    content.append("// ============================================================================")
    content.append("")
    content.append(generate_c_array(normal_solar, "normalSolarData", "float"))
    
    # ANOMALY SOLAR DATA
    content.append("// ============================================================================")
    content.append("// ANOMALY SOLAR/PV POWER DATA")
    content.append("// ============================================================================")
    content.append("")
    content.append(generate_c_array(anomaly_solar, "anomalySolarData", "float"))
    
    # NORMAL LOAD DATA
    content.append("// ============================================================================")
    content.append("// NORMAL LOAD/HOUSE POWER DATA")
    content.append("// ============================================================================")
    content.append("")
    content.append(generate_c_array(normal_load, "normalLoadData", "float"))
    
    # ANOMALY LOAD DATA
    content.append("// ============================================================================")
    content.append("// ANOMALY LOAD/HOUSE POWER DATA")
    content.append("// ============================================================================")
    content.append("")
    content.append(generate_c_array(anomaly_load, "anomalyLoadData", "float"))
    
    # Write to file
    with open(output_path, 'w') as f:
        f.write("\n".join(content))
    
    print(f"✓ Generated C header file: {output_path}")

def main():
    parser = argparse.ArgumentParser(
        description="Extract ESP32 data from CSV and generate C arrays"
    )
    parser.add_argument("--csv", 
                       default="ml/processed_1min_residential3_training.csv",
                       help="Path to CSV file")
    parser.add_argument("--normal", type=int, default=100,
                       help="Number of normal data points to extract")
    parser.add_argument("--anomaly", type=int, default=100,
                       help="Number of anomaly data points to extract")
    parser.add_argument("--output", default="ESP32_DATA_ARRAYS.h",
                       help="Output header file path")
    
    args = parser.parse_args()
    
    # Check if CSV exists
    if not os.path.exists(args.csv):
        print(f"❌ CSV file not found: {args.csv}")
        print(f"   Expected location: {os.path.abspath(args.csv)}")
        return
    
    print(f"📊 Reading CSV file: {args.csv}")
    print("")
    
    # Extract data
    result = extract_data_from_csv(args.csv, args.normal, args.anomaly)
    if not result:
        return
    
    normal_solar, anomaly_solar, normal_load, anomaly_load = result
    
    print("")
    print("📝 Generating C header file...")
    
    # Generate header file
    generate_header_file(normal_solar, anomaly_solar, normal_load, anomaly_load, args.output)
    
    print("")
    print(f"✅ Complete! Use the generated arrays in:")
    print(f"   - ESP32_SOLAR_DATA.ino")
    print(f"   - ESP32_LOAD_DATA.ino")
    print("")
    print("📋 Instructions:")
    print("   1. Open the generated .h file")
    print("   2. Copy the array definitions")
    print("   3. Replace the corresponding arrays in the .ino files")
    print("   4. Re-upload to ESP32 devices")

if __name__ == "__main__":
    main()
