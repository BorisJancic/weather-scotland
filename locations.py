# in python plot a map of scotland with the locations of the sepa stations

import matplotlib.pyplot as plt
import pandas as pd
import mplcursors
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import os
from main import load_stations

def plot_scotland_stations():
    """Plot a map of Scotland with SEPA station locations."""
    print("Loading stations from CSV...")
    df = load_stations()
    print(f"Found {len(df)} stations")
    
    # Filter to Scotland bounds
    bounds = {'min_lat': 54.5, 'max_lat': 61.0, 'min_lon': -8.0, 'max_lon': -0.5}
    df_filtered = df[
        (df['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (df['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    # Map extent (zoomed out)
    extent = {'min_lon': -9.0, 'max_lon': 0.5, 'min_lat': 54.0, 'max_lat': 61.5}
    
    # Create map with Mercator projection
    fig = plt.figure(figsize=(7, 9))
    ax = plt.axes(projection=ccrs.Mercator(central_longitude=(extent['min_lon'] + extent['max_lon']) / 2))
    ax.set_extent([extent['min_lon'], extent['max_lon'], extent['min_lat'], extent['max_lat']], crs=ccrs.PlateCarree())
    
    # Add features
    ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=0.8, edgecolor='gray')
    ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=0.5, edgecolor='gray', linestyle='--')
    ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor='lightgray', alpha=0.5)
    ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor='lightblue', alpha=0.5)
    ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor='lightblue', alpha=0.3)
    
    # Gridlines
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True, linewidth=0.5, color='gray', alpha=0.5, linestyle='--',
                     xlocs=range(-10, 2, 2), ylocs=range(54, 63, 2))
    gl.top_labels = gl.right_labels = False
    gl.xlabel_style = gl.ylabel_style = {'size': 9}
    
    # Plot stations
    scatter = ax.scatter(df_filtered['longitude'], df_filtered['latitude'], c='red', marker='o', s=50, alpha=0.7,
                         edgecolors='darkred', linewidths=0.8, label=f'SEPA Rainfall Stations ({len(df_filtered)})',
                         transform=ccrs.PlateCarree(), zorder=10)
    
    # Hover tooltips
    def format_tooltip(sel):
        row = df_filtered.iloc[sel.index]
        return f"Station ID: {row['station_id']}\nName: {row['name']}\nLocation: ({row['latitude']:.4f}, {row['longitude']:.4f})"
    
    mplcursors.cursor(scatter, hover=True).connect("add", lambda sel: sel.annotation.set_text(format_tooltip(sel)))
    
    ax.set_title(f'SEPA Rainfall Station Locations in Scotland\n({len(df_filtered)} stations)', 
                 fontsize=14, fontweight='bold', pad=20)
    ax.legend(loc='upper right', fontsize=10, framealpha=0.9)
    plt.tight_layout()
    
    # Ensure images folder exists
    os.makedirs('images', exist_ok=True)
    filename = os.path.join('images', 'scotland_sepa_stations_map.png')
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"Map saved to: {filename}")
    plt.show()
    return df_filtered

if __name__ == "__main__":
    stations_df = plot_scotland_stations()
    print(f"\nTotal stations plotted: {len(stations_df)}")
