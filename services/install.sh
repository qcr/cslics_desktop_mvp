#!/bin/bash

# Author: 	Alec Tutin
# Date:		2024-10-16

application_user="cslics"

# Make cslics user (if not already present)
id -u "$application_user" &>/dev/null

if [ $? -ne 0 ]; then
	echo "Creating $application_user user..."
	sudo adduser "$application_user"
fi

# Creating model storage directory
mkdir -p ~/cslics_config/models

# Copy project to /opt/cslics
script_directory=`dirname $0`
project_path=`realpath "$script_directory/.."`
project_name=`basename "$project_path"`

echo "Copying software to installation directory: /opt/cslics/$project_name"
sudo mkdir -p /opt/cslics/
sudo cp -R "$project_path" /opt/cslics/

# Copy service files to systemd directory
echo "Installing services..."

cd "$script_directory"
sudo cp cslics_desktop_mvp.service /lib/systemd/system/

# Enable services
sudo systemctl enable cslics_desktop_mvp.service --now

echo "Done!"
