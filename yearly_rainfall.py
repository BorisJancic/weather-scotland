# Get all weather stations and create a contour plot of yearly rainfall on a map of Scotland

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import ConvexHull
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import os
from main import load_stations, get_yearly_rainfall

def plot_yearly_rainfall_contour(year=None, min_rainfall=None, max_rainfall=None, buffer_radius=0.05, 
                                 softness=0.5, border_thickness=0.8, border_intensity=1.0, border_color='auto'):
    """Plot yearly rainfall contour on map of Scotland.
    
    Args:
        year: Year to plot (None for all available data)
        min_rainfall: Minimum rainfall value for color scale (mm). If None, uses data minimum
        max_rainfall: Maximum rainfall value for color scale (mm). If None, uses data maximum
        buffer_radius: Buffer radius as fraction of data range (0.05 = 5% slack beyond edge points)
        softness: Opacity of contour overlay (0.0 = transparent, 1.0 = opaque)
        border_thickness: Thickness of border lines
        border_intensity: Opacity of borders (0.0 = transparent, 1.0 = opaque)
        border_color: Color of borders (e.g., 'gray', 'black', 'blue')
    """
    print("Loading stations and rainfall data from CSV...")
    stations_df = load_stations()
    
    # Filter to Scotland bounds
    bounds = {'min_lat': 54.5, 'max_lat': 61.0, 'min_lon': -8.0, 'max_lon': -0.5}
    stations_df = stations_df[
        (stations_df['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (stations_df['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    print(f"Found {len(stations_df)} stations in Scotland")
    print("Calculating yearly rainfall totals...")
    
    # Get yearly rainfall totals (already includes latitude and longitude)
    yearly_totals = get_yearly_rainfall(year)
    
    if yearly_totals.empty:
        raise Exception("No rainfall data available for the specified year")
    
    # Filter to stations in Scotland bounds
    rainfall_df = yearly_totals[
        (yearly_totals['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (yearly_totals['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    if rainfall_df.empty:
        raise Exception("No rainfall data available for stations in Scotland bounds")
    
    # Keep original column name for CSV export, but use 'rainfall' for plotting
    rainfall_df_plot = rainfall_df.rename(columns={'yearly_rainfall_mm': 'rainfall'})
    print(f"\nFound rainfall data for {len(rainfall_df)} stations")
    
    # Auto-calculate min and max from data if not specified
    if min_rainfall is None:
        min_rainfall = rainfall_df_plot['rainfall'].min()
    if max_rainfall is None:
        max_rainfall = rainfall_df_plot['rainfall'].max()
    
    print(f"Rainfall range: {rainfall_df_plot['rainfall'].min():.1f} - {rainfall_df_plot['rainfall'].max():.1f} mm")
    print(f"Color scale range: {min_rainfall:.1f} - {max_rainfall:.1f} mm")
    
    # Map extent
    extent = {'min_lon': -9.0, 'max_lon': 0.5, 'min_lat': 54.0, 'max_lat': 61.5}
    
    # Create map with Mercator projection
    fig = plt.figure(figsize=(7, 9))
    ax = plt.axes(projection=ccrs.Mercator(central_longitude=(extent['min_lon'] + extent['max_lon']) / 2))
    ax.set_extent([extent['min_lon'], extent['max_lon'], extent['min_lat'], extent['max_lat']], crs=ccrs.PlateCarree())
    
    # Add map features - background layer (bottom)
    # Ocean and land first (white and blue background)
    ocean_color = 'lightblue'
    land_color = 'white'
    ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor=ocean_color, alpha=0.5, zorder=1)
    ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor=land_color, alpha=1.0, zorder=1)
    ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor=ocean_color, alpha=0.3, zorder=1)
    
    # Auto-calculate contrasting border color if not specified
    # Dark color contrasts well with both white (land) and light blue (ocean)
    if border_color == 'auto' or border_color is None:
        # Use dark gray/black for maximum contrast with light backgrounds
        border_color = '#2c2c2c'  # Dark gray that contrasts with both white and light blue
    
    # Gridlines
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True, linewidth=0.5, color='gray', alpha=0.5, linestyle='--',
                     xlocs=range(-10, 2, 2), ylocs=range(54, 63, 2))
    gl.top_labels = gl.right_labels = False
    gl.xlabel_style = gl.ylabel_style = {'size': 9}
    
    # Create grid for contour plot - extend well beyond data points for proper interpolation
    # Get actual data bounds with generous padding
    lon_min_data, lon_max_data = rainfall_df_plot['longitude'].min(), rainfall_df_plot['longitude'].max()
    lat_min_data, lat_max_data = rainfall_df_plot['latitude'].min(), rainfall_df_plot['latitude'].max()
    
    # Add generous padding around data points (20% on each side) to ensure contours wrap around
    lon_padding = (lon_max_data - lon_min_data) * 0.2
    lat_padding = (lat_max_data - lat_min_data) * 0.2
    
    # Create grid that extends well beyond both data points and map extent
    grid_lon_min = min(extent['min_lon'], lon_min_data - lon_padding)
    grid_lon_max = max(extent['max_lon'], lon_max_data + lon_padding)
    grid_lat_min = min(extent['min_lat'], lat_min_data - lat_padding)
    grid_lat_max = max(extent['max_lat'], lat_max_data + lat_padding)
    
    # Higher resolution grid for smoother contours
    grid_lon = np.linspace(grid_lon_min, grid_lon_max, 300)
    grid_lat = np.linspace(grid_lat_min, grid_lat_max, 300)
    grid_lon_2d, grid_lat_2d = np.meshgrid(grid_lon, grid_lat)
    
    # Interpolate rainfall data using RBF (Radial Basis Function) for smooth spatial interpolation
    # RBFInterpolator is designed for scattered spatial data and produces smooth surfaces
    points = rainfall_df_plot[['longitude', 'latitude']].values
    values = rainfall_df_plot['rainfall'].values
    
    # Create RBF interpolator with smooth kernel (thin_plate_spline or multiquadric)
    # This produces smooth, continuous surfaces suitable for map visualization
    rbf = RBFInterpolator(points, values, kernel='thin_plate_spline', smoothing=0.0)
    
    # Create grid points for interpolation
    grid_points = np.column_stack([grid_lon_2d.ravel(), grid_lat_2d.ravel()])
    
    # Interpolate onto grid
    grid_rainfall_flat = rbf(grid_points)
    grid_rainfall = grid_rainfall_flat.reshape(grid_lon_2d.shape)
    
    # Create expanded boundary around data points (give contours slack beyond edge points)
    # Calculate buffer distance based on buffer_radius parameter
    lon_range = lon_max_data - lon_min_data
    lat_range = lat_max_data - lat_min_data
    buffer_distance = min(lon_range, lat_range) * buffer_radius
    
    # Check which grid points are within the expanded boundary
    # Points are valid if they're within buffer_distance of any data point
    from scipy.spatial.distance import cdist
    distances = cdist(grid_points, points)
    min_distances = np.min(distances, axis=1)
    inside_mask = min_distances <= buffer_distance
    
    # Set values outside the expanded boundary to NaN
    grid_rainfall_flat = grid_rainfall.ravel()
    grid_rainfall_flat[~inside_mask] = np.nan
    grid_rainfall = grid_rainfall_flat.reshape(grid_lon_2d.shape)
    
    # Filter grid to map extent for display
    mask = ((grid_lon_2d >= extent['min_lon']) & (grid_lon_2d <= extent['max_lon']) &
            (grid_lat_2d >= extent['min_lat']) & (grid_lat_2d <= extent['max_lat']))
    grid_rainfall_display = grid_rainfall.copy()
    grid_rainfall_display[~mask] = np.nan
    
    # Create levels based on min_rainfall and max_rainfall
    # Ensure levels extend slightly below min to catch edge interpolation values
    num_levels = 30
    levels = np.linspace(min_rainfall, max_rainfall, num_levels)
    
    # Create contour plot with multi-colored colormap - middle layer
    # Use softness parameter to control overlay opacity
    contour = ax.contourf(grid_lon_2d, grid_lat_2d, grid_rainfall_display, levels=levels, 
                          transform=ccrs.PlateCarree(), cmap='viridis', alpha=softness, 
                          vmin=min_rainfall, vmax=max_rainfall, zorder=2, extend='both')
    contour_lines = ax.contour(grid_lon_2d, grid_lat_2d, grid_rainfall_display, levels=levels[::6],
                               transform=ccrs.PlateCarree(), colors='black', linewidths=0.5, 
                               alpha=0.4, zorder=3)
    
    # Add colorbar
    cbar = plt.colorbar(contour, ax=ax, orientation='vertical', pad=0.05, shrink=0.6)
    cbar.set_label('Yearly Rainfall (mm)', fontsize=10)
    # Set ticks at reasonable intervals
    tick_interval = (max_rainfall - min_rainfall) / 6
    cbar.set_ticks(np.arange(min_rainfall, max_rainfall + tick_interval, tick_interval))
    
    # Add borderlines - top layer (after contours)
    ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=border_thickness, 
                   edgecolor=border_color, alpha=border_intensity, zorder=4)
    ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=border_thickness * 0.6, 
                   edgecolor=border_color, linestyle='--', alpha=border_intensity, zorder=4)
    
    # Plot station locations - top layer
    scatter = ax.scatter(rainfall_df['longitude'], rainfall_df['latitude'], 
                        c='red', marker='o', s=30, alpha=0.8, edgecolors='darkred', 
                        linewidths=0.5, transform=ccrs.PlateCarree(), zorder=5, label='Stations')
    
    # Title
    year_label = f" ({year})" if year else " (all available data)"
    ax.set_title(f'Yearly Rainfall Contour Map of Scotland{year_label}\n({len(rainfall_df)} stations)', 
                 fontsize=14, fontweight='bold', pad=20)
    ax.legend(loc='upper right', fontsize=9, framealpha=0.9)
    
    plt.tight_layout()
    
    # Ensure images folder exists
    os.makedirs('images', exist_ok=True)
    filename = os.path.join('images', f'yearly_rainfall_contour{"_" + str(year) if year else ""}.png')
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"\nMap saved to: {filename}")
    
    # Save yearly rainfall data to CSV
    # Ensure data folder exists
    os.makedirs('data', exist_ok=True)
    csv_filename = os.path.join('data', f'yearly_rainfall_data{"_" + str(year) if year else ""}.csv')
    # Prepare data for CSV: station_id, station_name, latitude, longitude, year, yearly_rainfall_mm
    csv_data = rainfall_df.copy()  # rainfall_df has the original column names with yearly_rainfall_mm
    # Ensure we have the right columns in the right order
    output_cols = ['station_id', 'station_name', 'latitude', 'longitude']
    if 'year' in csv_data.columns:
        output_cols.append('year')
    output_cols.append('yearly_rainfall_mm')
    csv_data = csv_data[output_cols]
    csv_data = csv_data.sort_values(['station_id'] + (['year'] if 'year' in csv_data.columns else []))
    csv_data.to_csv(csv_filename, index=False)
    print(f"Yearly rainfall data saved to: {csv_filename}")
    
    plt.show()
    
    return rainfall_df

if __name__ == "__main__":
    # Configuration variables
    min_rainfall = None       # Minimum rainfall value for color scale (mm). None = use data minimum
    max_rainfall = None      # Maximum rainfall value for color scale (mm). None = use data maximum
    year = 2024               # Year to plot (None for all available data)
    buffer_radius = 0.20      # Buffer radius as fraction of data range (0.05 = 5% slack beyond edge points)
    softness = 0.8            # Opacity of contour overlay (0.0 = transparent, 1.0 = opaque)
    border_thickness = 1.5    # Thickness of border lines
    border_intensity = 1.0    # Opacity of borders (0.0 = transparent, 1.0 = opaque)
    border_color = 'black'     # Color of borders ('auto' for automatic contrast, or 'gray', 'black', 'blue', '#333333')
    
    # You can specify a year, or None for all available data
    # min_rainfall and max_rainfall will be auto-calculated from data if set to None
    rainfall_data = plot_yearly_rainfall_contour(year=year, min_rainfall=min_rainfall, 
                                                 max_rainfall=max_rainfall, buffer_radius=buffer_radius,
                                                 softness=softness, border_thickness=border_thickness,
                                                 border_intensity=border_intensity, border_color=border_color)
    print(f"\nTotal stations with rainfall data: {len(rainfall_data)}")

